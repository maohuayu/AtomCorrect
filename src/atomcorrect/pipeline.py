"""Configuration-driven and DataFrame-native residual correction workflows."""

import hashlib
import importlib.metadata
import json
import platform
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import yaml

from ._version import __version__
from .calibration import ConformalizedQuantile, build_calibrator
from .diagnostics import plots, summarize
from .inference import _predict_intervals, corrected, predict_frame
from .io import align, cmaq_grid, expand_ioapi_paths, station_csv
from .models import build_model, feature_matrix
from .validation import partition

RESERVED_COLUMNS = {
    "time",
    "station_id",
    "sim",
    "obs",
    "residual",
    "corrected",
    "lower",
    "upper",
    "split",
    "hour_sin",
    "hour_cos",
    "is_weekend",
    "sim_hour_sin",
    "sim_hour_cos",
    "grid_row",
    "grid_col",
    "grid_distance_km",
    "season",
    "episode",
    "_merge",
    "local_day",
    "local_hour",
    "mean",
    "count",
    "high_pollution",
    "predicted_residual",
    "model_residual",
}


def _sha(p: Path) -> str:
    with p.open("rb") as f:
        h = hashlib.sha256()
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
        return h.hexdigest()


def _validate_extras(extras: list[str]) -> None:
    if len(extras) != len(set(extras)) or set(extras) & RESERVED_COLUMNS:
        raise ValueError(
            "Additional features must be unique, non-reserved simulation-side columns"
        )


def _inputs(config: Path, cfg: dict):
    def path(p):
        return (config.parent / p).resolve()

    s, o = cfg["simulation"], cfg["observation"]
    extras = list(cfg.get("features", []))
    _validate_extras(extras)
    obs_path = path(o["path"])
    fmt = s.get("format", "csv")
    if fmt == "csv":
        sim_path = path(s["path"])
        source_paths = [sim_path, obs_path]
        sim = station_csv(
            sim_path,
            "sim",
            s["timezone"],
            s.get("scale", 1.0),
            s.get("columns"),
            extras,
            solar=cfg.get("time_encoding", "utc").lower() == "solar",
        )
    elif fmt == "ioapi":
        conc_paths = expand_ioapi_paths(s["path"], base_dir=config.parent)
        met_paths = (
            expand_ioapi_paths(s["met_path"], base_dir=config.parent)
            if s.get("met_path") is not None
            else []
        )
        grid_path = path(s["grid_path"])
        stations_path = path(s["stations_path"])
        source_paths = [*conc_paths, *met_paths, obs_path, grid_path, stations_path]
        sim = cmaq_grid(
            conc_paths,
            grid_path,
            stations_path,
            s["variable"],
            s["timezone"],
            s.get("layer", 0),
            s.get("scale", 1.0),
            s.get("max_distance_km"),
            extra_variables=extras,
            met_path=met_paths or None,
        )
    else:
        raise ValueError("simulation.format must be csv or ioapi")
    obs = station_csv(
        obs_path, "obs", o["timezone"], o.get("scale", 1.0), o.get("columns")
    )
    data, audit = align(sim, obs)
    return data, audit, source_paths, extras


@dataclass
class ExperimentResult:
    """In-memory artifacts of a fitted bias-correction and calibration experiment."""

    data: pd.DataFrame
    predictions: pd.DataFrame
    metrics: pd.DataFrame
    daily: pd.DataFrame
    split_audit: pd.DataFrame
    alignment_audit: dict[str, Any]
    model: Any
    calibrator: Any
    features: list[str]
    metadata: dict[str, Any]

    @property
    def bundle(self) -> dict[str, Any]:
        return {
            "model": self.model,
            "calibrator": self.calibrator,
            "features": self.features,
            "metadata": self.metadata,
        }

    def predict(self, simulation_frame: pd.DataFrame) -> pd.DataFrame:
        """Predict corrected concentrations and intervals on a new simulation DataFrame."""
        return predict_frame(self.bundle, simulation_frame)

    def save(
        self,
        output: str | Path,
        *,
        config_path: Path | None = None,
        source_paths: list[Path] | tuple[Path, ...] = (),
    ) -> Path:
        """Persist predictions, diagnostics, HTML summary, and joblib model bundle."""
        out = Path(output).resolve()
        if out.exists() and (not out.is_dir() or any(out.iterdir())):
            raise FileExistsError(f"Output must be a new or empty directory: {out}")
        out.mkdir(parents=True, exist_ok=True)

        meta = dict(self.metadata)
        if source_paths:
            meta["input_sha256"] = [
                {"file": p.name, "sha256": _sha(p)} for p in source_paths
            ]

        self.data.to_csv(out / "aligned_data.csv", index=False)
        self.predictions.to_csv(out / "test_predictions.csv", index=False)
        self.metrics.to_csv(out / "metrics.csv", index=False)
        self.daily.to_csv(out / "daily_pollution.csv", index=False)
        self.split_audit.to_csv(out / "split_audit.csv", index=False)
        (out / "alignment_audit.json").write_text(
            json.dumps(self.alignment_audit, indent=2), encoding="utf-8"
        )
        (out / "run_metadata.json").write_text(
            json.dumps(meta, indent=2), encoding="utf-8"
        )
        if config_path is not None:
            shutil.copyfile(config_path, out / "config.yaml")
        joblib.dump(
            {
                "model": self.model,
                "calibrator": self.calibrator,
                "features": self.features,
                "metadata": meta,
            },
            out / "model.joblib",
        )
        unit = meta["unit"]
        plots(self.predictions, out, unit)
        (out / "report.html").write_text(
            "<!doctype html><html lang='en'><meta charset='utf-8'><title>AtomCorrect report</title>"
            "<style>body{font:15px system-ui;max-width:1100px;margin:3rem auto;padding:1rem;color:#173348}table{border-collapse:collapse;width:100%;font-size:13px}td,th{padding:7px;border-bottom:1px solid #ddd;text-align:right}img{max-width:100%}</style>"
            "<h1>AtomCorrect · Independent test report</h1><p>Residual = observation minus simulation. MB = prediction minus observation.</p>"
            "<h2>Overall metrics</h2>"
            + self.metrics.loc[self.metrics.group == "overall"].to_html(
                index=False, float_format=lambda z: f"{z:.3f}"
            )
            + "<h2>Partition audit (UTC)</h2>"
            + self.split_audit.to_html(index=False)
            + "<h2>Evaluation figures</h2><img src='scatter.png' alt='Observed versus predicted'><img src='timeseries.png' alt='Station time series'>"
            "<h2>Group metrics</h2>"
            + self.metrics.to_html(index=False, float_format=lambda z: f"{z:.3f}")
            + "<p>Intervals use split/normalized/CQR conformal calibration; temporal/spatial dependence may invalidate nominal coverage guarantees. Daily pollution groups are retrospective diagnostics, not regulatory determinations.</p></html>",
            encoding="utf-8",
        )
        return out


def _prepare_aligned_frame(data: pd.DataFrame, extras: list[str]) -> pd.DataFrame:
    missing = {"station_id", "time", "sim", "obs", *extras} - set(data.columns)
    if missing:
        raise ValueError(f"Missing required aligned columns: {sorted(missing)}")
    df = data.copy()
    df["time"] = pd.to_datetime(df["time"], format="mixed")
    if df["time"].dt.tz is None:
        raise ValueError("Aligned DataFrame timestamps must be timezone-aware")
    df["time"] = df["time"].dt.tz_convert("UTC")
    df["station_id"] = df["station_id"].astype("string")
    if "residual" not in df.columns:
        df["residual"] = df["obs"] - df["sim"]
    return df


def fit_experiment(
    data: pd.DataFrame,
    *,
    features=(),
    model: str = "linear",
    estimator=None,
    model_params: dict | None = None,
    n_jobs: int = 1,
    time_encoding: str = "utc",
    interactions: bool = False,
    weekend: bool = False,
    split: dict | None = None,
    calibration: str = "split",
    calibration_params: dict | None = None,
    coverage: float = 0.9,
    seed: int = 42,
    evaluation_timezone: str = "UTC",
    daily_threshold: float = 75.0,
    min_daily_hours: int = 20,
    unit: str = "ug/m3",
    alignment_audit: dict | None = None,
    simulation_defaults: dict | None = None,
) -> ExperimentResult:
    """Fit residual correction and conformal intervals directly on an in-memory DataFrame."""
    extras = list(features)
    _validate_extras(extras)
    df = _prepare_aligned_frame(data, extras)
    spl = dict(split or {})
    df["split"] = partition(df, **spl)
    paired = df.obs.notna()
    train = (df.split == "train") & paired
    cal = (df.split == "calibration") & paired
    test = df.split == "test"
    if not cal.any() or not train.any() or not (test & paired).any():
        raise ValueError(
            "Training, calibration and test blocks must contain paired observations"
        )

    threshold = float(daily_threshold)
    if (
        not np.isfinite(threshold)
        or threshold < 0
        or not isinstance(min_daily_hours, int)
        or not 1 <= min_daily_hours <= 25
    ):
        raise ValueError("Invalid daily threshold or min_daily_hours")

    model_name = type(estimator).__qualname__ if estimator is not None else model
    fitted_model = build_model(
        model_name,
        seed,
        estimator=estimator,
        params=model_params,
        n_jobs=n_jobs,
    )
    x = feature_matrix(
        df,
        extras,
        time_encoding=time_encoding,
        interactions=interactions,
        weekend=weekend,
    )
    fitted_model.fit(x.loc[train], df.loc[train, "residual"])

    def predict_point(mask):
        return corrected(fitted_model, x.loc[mask])

    calibrator = build_calibrator(
        calibration, coverage, seed=seed, **(calibration_params or {})
    )
    if isinstance(calibrator, ConformalizedQuantile):
        calibrator.fit_quantiles(x.loc[train], df.loc[train, "obs"])
    calibrator.fit(df.loc[cal, "obs"], predict_point(cal), features=x.loc[cal])

    predictions = df.loc[test].copy()
    predictions["corrected"] = predict_point(test)
    predictions["predicted_residual"] = predictions.corrected - predictions.sim
    predictions["lower"], predictions["upper"] = _predict_intervals(
        calibrator, predictions.corrected.to_numpy(), x.loc[test]
    )

    table, daily = summarize(
        predictions, threshold, evaluation_timezone, min_daily_hours, coverage=coverage
    )
    table["coverage_gap"] = table.picp - coverage

    split_audit = (
        df.groupby("split")
        .agg(
            rows=("sim", "size"),
            paired=("obs", "count"),
            start=("time", "min"),
            end=("time", "max"),
        )
        .reset_index()
    )

    versions = {
        k: importlib.metadata.version(k)
        for k in ["numpy", "pandas", "scikit-learn", "matplotlib", "joblib", "PyYAML"]
    }
    if model_name == "xgboost":
        versions["xgboost"] = importlib.metadata.version("xgboost")

    audit = (
        dict(alignment_audit)
        if alignment_audit is not None
        else {
            "simulation_rows": int(df.sim.notna().sum()),
            "observation_rows": int(df.obs.notna().sum()),
            "matched_keys": int((df.sim.notna() & df.obs.notna()).sum()),
            "simulation_only_keys": int((df.sim.notna() & df.obs.isna()).sum()),
            "observation_only_keys": 0,
            "invalid_simulation": int(df.sim.isna().sum()),
            "invalid_observation": int(df.obs.isna().sum()),
            "valid_pairs": int(df.obs.notna().sum()),
        }
    )

    meta = {
        "version": __version__,
        "model": model_name,
        "calibration_method": calibration,
        "strategy": spl.get("strategy", "time"),
        "seed": seed,
        "coverage_target": coverage,
        "calibration_radius": calibrator.radius_,
        "calibration_pairs": calibrator.n_,
        "unit": unit,
        "evaluation_timezone": evaluation_timezone,
        "daily_threshold": threshold,
        "min_daily_hours": min_daily_hours,
        "features": list(x.columns),
        "feature_options": {
            "time_encoding": time_encoding,
            "interactions": bool(interactions),
            "weekend": bool(weekend),
        },
        "simulation_defaults": dict(simulation_defaults or {}),
        "python": platform.python_version(),
        "dependencies": versions,
        "input_sha256": [],
        "warning": "Serial and spatial dependence can invalidate ordinary split conformal coverage guarantees. Report empirical coverage on the independent test block.",
    }
    return ExperimentResult(
        data=df,
        predictions=predictions,
        metrics=table,
        daily=daily,
        split_audit=split_audit,
        alignment_audit=audit,
        model=fitted_model,
        calibrator=calibrator,
        features=extras,
        metadata=meta,
    )


def run(config: str | Path, *, estimator=None) -> Path:
    """Run an experiment from YAML; input/output paths inside YAML are relative to YAML."""
    config = Path(config).resolve()
    cfg = yaml.safe_load(config.read_text(encoding="utf-8"))

    data, audit, source_paths, extras = _inputs(config, cfg)
    s, o = cfg["simulation"], cfg["observation"]
    sim_defaults = {
        "timezone": s["timezone"],
        "scale": float(s.get("scale", 1.0)),
        "columns": s.get("columns"),
    }
    result = fit_experiment(
        data,
        features=extras,
        model=cfg.get("model", "linear"),
        estimator=estimator,
        model_params=cfg.get("model_params"),
        n_jobs=int(cfg.get("n_jobs", 1)),
        time_encoding=cfg.get("time_encoding", "utc"),
        interactions=bool(cfg.get("interactions", False)),
        weekend=bool(cfg.get("weekend", False)),
        split=cfg.get("split"),
        calibration=cfg.get("calibration", "split"),
        calibration_params=cfg.get("calibration_params"),
        coverage=cfg.get("coverage", 0.9),
        seed=cfg.get("seed", 42),
        evaluation_timezone=cfg.get("evaluation_timezone", o["timezone"]),
        daily_threshold=cfg.get("daily_threshold", 75),
        min_daily_hours=cfg.get("min_daily_hours", 20),
        unit=cfg.get("unit", "ug/m3"),
        alignment_audit=audit,
        simulation_defaults=sim_defaults,
    )
    out = (config.parent / cfg.get("output", "results")).resolve()
    return result.save(out, config_path=config, source_paths=source_paths)
