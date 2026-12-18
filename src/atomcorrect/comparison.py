"""Compare point predictions using identical held-out station-hours (YAML or DataFrame)."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml
from matplotlib.figure import Figure

from .folds import folds
from .inference import corrected
from .metrics import metrics
from .models import build_model, feature_matrix
from .pipeline import _inputs, _prepare_aligned_frame, _sha, _validate_extras
from .validation import partition

DEFAULT = ("mean_bias", "linear", "random_forest")


def _chart(board, unit, out):
    fig = Figure(figsize=(8, 2 + len(board) * 0.52), layout="constrained")
    ax = fig.subplots()
    bars = ax.barh(
        board.model,
        board.rmse,
        height=0.55,
        color=["#97b4cd" if m == "raw" else "#008d89" for m in board.model],
    )
    ax.bar_label(bars, fmt="%.3f", padding=5)
    ax.set_xlim(0, max(board.rmse.max() * 1.25, 0.01))
    ax.invert_yaxis()
    ax.spines[:].set_visible(False)
    ax.set_xlabel(f"RMSE ({unit})")
    ax.set_title("AtomCorrect  /  Held-out station-hours", loc="left", weight="bold")
    fig.savefig(out / "comparison.png", dpi=160)


def _site_improvement(full: pd.DataFrame, model_names: tuple[str, ...]) -> dict[str, tuple[int, float]]:
    """Count and percentage of evaluated stations where model RMSE < raw RMSE."""
    by_site = full.groupby("station_id", sort=False)
    raw_se = (full["raw"] - full["obs"]) ** 2
    raw_site_rmse = np.sqrt(raw_se.groupby(full["station_id"], sort=False).mean())
    n_sites = len(by_site)
    stats = {}
    for m in model_names:
        if m == "raw":
            stats[m] = (0, 0.0)
            continue
        mod_se = (full[m] - full["obs"]) ** 2
        mod_site_rmse = np.sqrt(mod_se.groupby(full["station_id"], sort=False).mean())
        improved = int((mod_site_rmse < raw_site_rmse).sum())
        pct = float(100.0 * improved / n_sites) if n_sites else np.nan
        stats[m] = (improved, pct)
    return stats


@dataclass
class ComparisonResult:
    """In-memory multi-model holdout or cross-validation comparison results."""

    leaderboard: pd.DataFrame
    fold_metrics: pd.DataFrame
    fold_audit: pd.DataFrame
    predictions: pd.DataFrame
    metadata: dict[str, Any]

    def save(
        self,
        output: str | Path,
        *,
        config_path: Path | None = None,
        source_paths: list[Path] | tuple[Path, ...] = (),
    ) -> Path:
        out = Path(output).resolve()
        if out.exists():
            raise FileExistsError(out)
        meta = dict(self.metadata)
        if source_paths:
            meta["inputs"] = [
                {"file": p.name, "sha256": _sha(p)} for p in source_paths
            ]
        out.mkdir(parents=True)
        if config_path is not None:
            (out / "config.yaml").write_bytes(config_path.read_bytes())
        (out / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        for key, frame in (
            ("leaderboard", self.leaderboard),
            ("fold_metrics", self.fold_metrics),
            ("fold_audit", self.fold_audit),
            ("predictions", self.predictions),
        ):
            frame.to_csv(out / f"{key}.csv", index=False)
        _chart(self.leaderboard, meta["unit"], out)
        return out


def compare_frame(
    data: pd.DataFrame,
    *,
    features=(),
    models=None,
    estimators: dict[str, Any] | None = None,
    strategy: str | None = None,
    split: dict | None = None,
    n_splits: int = 3,
    gap_hours: float = 0,
    buffer_km: float = 0,
    stations: str | Path | None = None,
    group_col=None,
    seed: int = 42,
    unit: str = "ug/m3",
    time_encoding: str = "utc",
    interactions: bool = False,
    weekend: bool = False,
    model_params: dict[str, dict] | None = None,
    n_jobs: int = 1,
    alignment_audit: dict | None = None,
) -> ComparisonResult:
    """Compare models on identical held-out or cross-validated station-hours in memory."""
    extras = list(features)
    _validate_extras(extras)
    custom = dict(estimators or {})
    names = list(DEFAULT if models is None and not custom else (models or ()))
    all_candidates = [*names, *custom.keys()]
    if (
        not isinstance(names, list)
        or not all_candidates
        or not all(isinstance(m, str) for m in all_candidates)
        or len(set(all_candidates)) != len(all_candidates)
        or "raw" in all_candidates
    ):
        raise ValueError("Specify unique model names; raw is included automatically")

    df = _prepare_aligned_frame(data, extras)
    if strategy is None:
        if gap_hours or buffer_km or stations is not None or group_col is not None or n_splits != 3:
            raise ValueError("CV settings require a strategy")
        role = partition(df, **(split or {}))
        splits = [(role == "train", role == "test")]
    else:
        splits = folds(
            df,
            strategy,
            n_splits,
            seed=seed,
            gap_hours=gap_hours,
            buffer_km=buffer_km,
            stations=stations,
            group_col=group_col,
        )

    x = feature_matrix(
        df,
        extras,
        time_encoding=time_encoding,
        interactions=interactions,
        weekend=weekend,
    )
    paired = df.obs.notna()
    per_model_params = dict(model_params or {})
    predictions, scores, counts = [], [], []
    for i, (tr, te) in enumerate(splits, 1):
        train, test = tr & paired, te & paired
        if not train.any() or not test.any():
            raise ValueError(f"Fold {i} has no paired training or test rows")
        for label, mask in (("train", tr), ("test", te), ("excluded", ~(tr | te))):
            part = df.loc[mask]
            counts.append(
                {
                    "fold": i,
                    "role": label,
                    "rows": len(part),
                    "paired": int(part.obs.count()),
                    "sites": int(part.station_id.nunique()),
                    "start": part.time.min(),
                    "end": part.time.max(),
                }
            )
        pred = df.loc[test, ["time", "station_id", "obs", "sim"]].rename(
            columns={"sim": "raw"}
        )
        pred["fold"] = i
        for name in all_candidates:
            est = custom.get(name)
            model = build_model(
                name,
                seed,
                estimator=est,
                params=per_model_params.get(name),
                n_jobs=n_jobs,
            )
            model.fit(x.loc[train], df.loc[train, "residual"])
            pred[name] = corrected(model, x.loc[test])
            if not np.isfinite(pred[name]).all():
                raise ValueError("Nonfinite prediction")
        for name in ("raw", *all_candidates):
            scores.append({"fold": i, "model": name, **metrics(pred.obs, pred[name])})
        predictions.append(pred)

    full = pd.concat(predictions, verify_integrity=True)
    fold_df = pd.DataFrame(scores)
    evaluated = ("raw", *all_candidates)
    board = pd.DataFrame(
        [{"model": m, **metrics(full.obs, full[m])} for m in evaluated]
    ).sort_values("rmse", kind="stable")

    raw_row = board.loc[board.model == "raw"].iloc[0]
    board["rmse_gain"] = raw_row["rmse"] - board.rmse
    board["mae_gain"] = raw_row["mae"] - board.mae
    site_stats = _site_improvement(full, evaluated)
    board["sites_improved"] = [site_stats[m][0] for m in board.model]
    board["sites_improved_pct"] = [site_stats[m][1] for m in board.model]
    fold_std = (
        fold_df.groupby("model")["rmse"].std(ddof=1)
        if len(predictions) > 1
        else pd.Series(np.nan, index=evaluated)
    )
    board["fold_rmse_std"] = [float(fold_std.get(m, np.nan)) for m in board.model]
    board.insert(0, "rank", board.rmse.rank(method="min").astype(int))

    meta = {
        "strategy": strategy or "holdout",
        "folds": len(predictions),
        "seed": seed,
        "models": all_candidates,
        "unit": unit,
        "gap_hours": gap_hours,
        "buffer_km": buffer_km,
        "group_col": (
            list(group_col)
            if isinstance(group_col, (list, tuple))
            else group_col
        ),
        "feature_options": {
            "time_encoding": time_encoding,
            "interactions": bool(interactions),
            "weekend": bool(weekend),
        },
        "alignment": alignment_audit or {},
        "inputs": [],
    }
    return ComparisonResult(
        leaderboard=board.reset_index(drop=True),
        fold_metrics=fold_df,
        fold_audit=pd.DataFrame(counts),
        predictions=full,
        metadata=meta,
    )


def compare(
    config,
    output,
    *,
    models=None,
    estimators: dict[str, Any] | None = None,
    strategy=None,
    n_splits=3,
    gap_hours=0,
    buffer_km=0,
    stations=None,
    group_col=None,
    n_jobs: int | None = None,
):
    """Compare on the YAML holdout or run repeated point-prediction folds."""
    config = Path(config).resolve()
    out = Path(output).resolve()
    if out.exists():
        raise FileExistsError(out)
    cfg = yaml.safe_load(config.read_text(encoding="utf-8"))
    if models is not None and not isinstance(models, (list, tuple)):
        raise ValueError("Specify unique model names; raw is included automatically")
    data, audit, paths, extras = _inputs(config, cfg)
    if buffer_km and stations is not None:
        paths.append(Path(stations).resolve())
    raw_mp = cfg.get("model_params")
    per_model_mp = (
        raw_mp
        if isinstance(raw_mp, dict) and all(isinstance(v, dict) for v in raw_mp.values())
        else None
    )
    eff_group = group_col if group_col is not None else cfg.get("group_col")
    result = compare_frame(
        data,
        features=extras,
        models=list(models) if models is not None else None,
        estimators=estimators,
        strategy=strategy,
        split=cfg.get("split"),
        n_splits=n_splits,
        gap_hours=gap_hours,
        buffer_km=buffer_km,
        stations=stations,
        group_col=eff_group if strategy in ("space", "joint") else group_col,
        seed=cfg.get("seed", 42),
        unit=cfg.get("unit", "ug/m3"),
        time_encoding=cfg.get("time_encoding", "utc"),
        interactions=bool(cfg.get("interactions", False)),
        weekend=bool(cfg.get("weekend", False)),
        model_params=per_model_mp,
        n_jobs=int(n_jobs if n_jobs is not None else cfg.get("n_jobs", 1)),
        alignment_audit=audit,
    )
    return result.save(out, config_path=config, source_paths=paths)
