"""Configuration-driven, chronological residual correction workflow."""

import hashlib
import json
import platform
import shutil
from pathlib import Path

import joblib
import numpy as np
import yaml

from .calibration import SplitConformal
from .diagnostics import plots, summarize
from .inference import corrected
from .io import align, cmaq_grid, station_csv
from .models import build_model, feature_matrix
from .validation import partition


def _sha(p):
    with p.open("rb") as f:
        h = hashlib.sha256()
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
        return h.hexdigest()


def _inputs(config, cfg):
    def path(p):
        return (config.parent / p).resolve()

    s, o = cfg["simulation"], cfg["observation"]
    extras = list(cfg.get("features", []))
    if len(extras) != len(set(extras)) or set(extras) & {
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
    }:
        raise ValueError(
            "Additional features must be unique, non-reserved simulation-side columns"
        )
    source_paths = [path(s["path"]), path(o["path"])]
    if s.get("format", "csv") == "csv":
        sim = station_csv(
            source_paths[0],
            "sim",
            s["timezone"],
            s.get("scale", 1.0),
            s.get("columns"),
            extras,
        )
    elif s["format"] == "ioapi":
        if extras:
            raise ValueError("Extra features require station CSV input")
        source_paths += [path(s["grid_path"]), path(s["stations_path"])]
        sim = cmaq_grid(
            source_paths[0],
            source_paths[2],
            source_paths[3],
            s["variable"],
            s["timezone"],
            s.get("layer", 0),
            s.get("scale", 1.0),
            s.get("max_distance_km"),
        )
    else:
        raise ValueError("simulation.format must be csv or ioapi")
    obs = station_csv(
        source_paths[1], "obs", o["timezone"], o.get("scale", 1.0), o.get("columns")
    )
    data, audit = align(sim, obs)
    return data, audit, source_paths, extras


def run(config: str | Path, *, estimator=None) -> Path:
    """Run an experiment from YAML; input/output paths are relative to YAML."""
    config = Path(config).resolve()
    cfg = yaml.safe_load(config.read_text(encoding="utf-8"))

    data, audit, source_paths, extras = _inputs(config, cfg)
    o = cfg["observation"]

    def path(p):
        return (config.parent / p).resolve()

    spl = cfg.get("split", {})
    data["split"] = partition(data, **spl)
    paired = data.obs.notna()
    train = (data.split == "train") & paired
    cal = (data.split == "calibration") & paired
    test = data.split == "test"
    if not cal.any() or not train.any() or not (test & paired).any():
        raise ValueError(
            "Training, calibration and test blocks must contain paired observations"
        )
    m = cfg.get("model", "linear")
    if estimator is not None:
        m = type(estimator).__qualname__
    model = build_model(m, cfg.get("seed", 42), estimator=estimator)
    x = feature_matrix(data, extras)
    model.fit(x.loc[train], data.loc[train, "residual"])

    def predict(mask):
        return corrected(model, x.loc[mask])

    coverage = cfg.get("coverage", 0.9)
    calibrator = SplitConformal(coverage).fit(data.loc[cal, "obs"], predict(cal))
    predictions = data.loc[test].copy()
    predictions["corrected"] = predict(test)
    predictions["predicted_residual"] = predictions.corrected - predictions.sim
    predictions["lower"], predictions["upper"] = calibrator.predict(
        predictions.corrected
    )
    timezone = cfg.get("evaluation_timezone", o["timezone"])
    threshold = float(cfg.get("daily_threshold", 75))
    min_hours = cfg.get("min_daily_hours", 20)
    if (
        not np.isfinite(threshold)
        or threshold < 0
        or not isinstance(min_hours, int)
        or not 1 <= min_hours <= 25
    ):
        raise ValueError("Invalid daily threshold or min_daily_hours")
    unit = cfg.get("unit", "ug/m3")
    table, daily = summarize(predictions, threshold, timezone, min_hours)
    table["coverage_gap"] = table.picp - coverage
    out = path(cfg.get("output", "results"))
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise FileExistsError(f"Output must be a new or empty directory: {out}")
    out.mkdir(parents=True, exist_ok=True)
    data.to_csv(out / "aligned_data.csv", index=False)
    predictions.to_csv(out / "test_predictions.csv", index=False)
    table.to_csv(out / "metrics.csv", index=False)
    daily.to_csv(out / "daily_pollution.csv", index=False)
    split_audit = (
        data.groupby("split")
        .agg(
            rows=("sim", "size"),
            paired=("obs", "count"),
            start=("time", "min"),
            end=("time", "max"),
        )
        .reset_index()
    )
    split_audit.to_csv(out / "split_audit.csv", index=False)
    (out / "alignment_audit.json").write_text(
        json.dumps(audit, indent=2), encoding="utf-8"
    )

    import importlib.metadata

    versions = {
        k: importlib.metadata.version(k)
        for k in ["numpy", "pandas", "scikit-learn", "matplotlib", "joblib", "PyYAML"]
    }
    if m == "xgboost":
        versions["xgboost"] = importlib.metadata.version("xgboost")
    meta = {
        "version": "0.3.0",
        "model": m,
        "strategy": spl.get("strategy", "time"),
        "seed": cfg.get("seed", 42),
        "coverage_target": coverage,
        "calibration_radius": calibrator.radius_,
        "calibration_pairs": calibrator.n_,
        "unit": unit,
        "evaluation_timezone": timezone,
        "daily_threshold": threshold,
        "min_daily_hours": min_hours,
        "features": list(x.columns),
        "python": platform.python_version(),
        "dependencies": versions,
        "input_sha256": [{"file": p.name, "sha256": _sha(p)} for p in source_paths],
        "warning": "Serial and spatial dependence can invalidate ordinary split conformal coverage guarantees. Report empirical coverage on the independent test block.",
    }
    (out / "run_metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    shutil.copyfile(config, out / "config.yaml")
    joblib.dump(
        {
            "model": model,
            "calibrator": calibrator,
            "features": extras,
            "metadata": meta,
        },
        out / "model.joblib",
    )
    plots(predictions, out, unit)
    (out / "report.html").write_text(
        "<!doctype html><html lang='en'><meta charset='utf-8'><title>AtomCorrect report</title>"
        "<style>body{font:15px system-ui;max-width:1100px;margin:3rem auto;padding:1rem;color:#173348}table{border-collapse:collapse;width:100%;font-size:13px}td,th{padding:7px;border-bottom:1px solid #ddd;text-align:right}img{max-width:100%}</style>"
        "<h1>AtomCorrect · Independent test report</h1><p>Residual = observation minus simulation. MB = prediction minus observation.</p>"
        "<h2>Overall metrics</h2>"
        + table.loc[table.group == "overall"].to_html(
            index=False, float_format=lambda z: f"{z:.3f}"
        )
        + "<h2>Partition audit (UTC)</h2>"
        + split_audit.to_html(index=False)
        + "<h2>Evaluation figures</h2><img src='scatter.png' alt='Observed versus predicted'><img src='timeseries.png' alt='Station time series'>"
        "<h2>Group metrics</h2>"
        + table.to_html(index=False, float_format=lambda z: f"{z:.3f}")
        + "<p>Intervals use ordinary split conformal calibration; temporal/spatial dependence may invalidate nominal coverage guarantees. Daily pollution groups are retrospective diagnostics, not regulatory determinations.</p></html>",
        encoding="utf-8",
    )
    return out
