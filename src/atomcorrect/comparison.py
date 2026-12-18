"""Compare point predictions using identical held-out station-hours."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from matplotlib.figure import Figure

from .folds import folds
from .inference import corrected
from .metrics import metrics
from .models import build_model, feature_matrix
from .pipeline import _inputs, _sha
from .validation import partition

DEFAULT = ("mean_bias", "linear", "random_forest")


def _chart(board, unit, out):
    fig = Figure(figsize=(8, 2 + len(board) * 0.52), layout="constrained")
    ax = fig.subplots()
    bars = ax.barh(board.model, board.rmse, height=.55,
                   color=["#97b4cd" if m == "raw" else "#008d89" for m in board.model])
    ax.bar_label(bars, fmt="%.3f", padding=5)
    ax.set_xlim(0, max(board.rmse.max() * 1.25, .01))
    ax.invert_yaxis()
    ax.spines[:].set_visible(False)
    ax.set_xlabel(f"RMSE ({unit})")
    ax.set_title("AtomCorrect  /  Held-out station-hours", loc="left", weight="bold")
    fig.savefig(out / "comparison.png", dpi=160)


def compare(config, output, *, models=None, strategy=None, n_splits=3,
            gap_hours=0, buffer_km=0, stations=None):
    """Compare on the YAML holdout or run repeated point-prediction folds."""
    config = Path(config).resolve()
    out = Path(output).resolve()
    if out.exists():
        raise FileExistsError(out)
    cfg = yaml.safe_load(config.read_text(encoding="utf-8"))
    names = DEFAULT if models is None else models
    if (not isinstance(names, (list, tuple)) or not names
            or not all(isinstance(m, str) for m in names)
            or len(set(names)) != len(names) or "raw" in names):
        raise ValueError("Specify unique model names; raw is included automatically")
    data, audit, paths, extras = _inputs(config, cfg)
    seed = cfg.get("seed", 42)
    if strategy is None:
        if gap_hours or buffer_km or stations is not None or n_splits != 3:
            raise ValueError("CV settings require a strategy")
        role = partition(data, **cfg.get("split", {}))
        splits = [(role == "train", role == "test")]
    else:
        splits = folds(data, strategy, n_splits, seed=seed, gap_hours=gap_hours,
                       buffer_km=buffer_km, stations=stations)
        if buffer_km:
            paths.append(Path(stations))
    x = feature_matrix(data, extras)
    paired = data.obs.notna()
    predictions, scores, counts = [], [], []
    for i, (tr, te) in enumerate(splits, 1):
        train, test = tr & paired, te & paired
        if not train.any() or not test.any():
            raise ValueError(f"Fold {i} has no paired training or test rows")
        for label, mask in (("train", tr), ("test", te), ("excluded", ~(tr | te))):
            part = data.loc[mask]
            counts.append({
                "fold": i, "role": label, "rows": len(part),
                "paired": part.obs.count(), "sites": part.station_id.nunique(),
                "start": part.time.min(), "end": part.time.max(),
            })
        pred = data.loc[test, ["time", "station_id", "obs", "sim"]].rename(
            columns={"sim": "raw"})
        pred["fold"] = i
        for name in names:
            model = build_model(name, seed)
            model.fit(x.loc[train], data.loc[train, "residual"])
            pred[name] = corrected(model, x.loc[test])
            if not np.isfinite(pred[name]).all():
                raise ValueError("Nonfinite prediction")
        for name in ("raw", *names):
            scores.append(dict(fold=i, model=name, **metrics(pred.obs, pred[name])))
        predictions.append(pred)
    full = pd.concat(predictions, verify_integrity=True)
    board = pd.DataFrame([dict(model=m, **metrics(full.obs, full[m]))
                          for m in ("raw", *names)]).sort_values("rmse", kind="stable")
    board["rmse_gain"] = board.loc[board.model == "raw", "rmse"].iloc[0] - board.rmse
    board.insert(0, "rank", board.rmse.rank(method="min").astype(int))
    unit = cfg.get("unit", "ug/m3")
    meta = {
        "strategy": strategy or "holdout", "folds": len(predictions), "seed": seed,
        "models": list(names), "unit": unit, "gap_hours": gap_hours,
        "buffer_km": buffer_km, "alignment": audit,
        "inputs": [{"file": p.name, "sha256": _sha(p)} for p in paths],
    }
    out.mkdir(parents=True)
    (out / "config.yaml").write_bytes(config.read_bytes())
    (out / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    for key, frame in (("leaderboard", board), ("fold_metrics", pd.DataFrame(scores)),
                       ("fold_audit", pd.DataFrame(counts)), ("predictions", full)):
        frame.to_csv(out / f"{key}.csv", index=False)
    _chart(board, unit, out)
    return out
