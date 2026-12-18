"""Prediction with a trusted, version-compatible AtomCorrect artifact or bundle."""

import inspect
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from .io import station_csv
from .models import feature_matrix


def corrected(model, features: pd.DataFrame) -> np.ndarray:
    """Validate one finite residual per row before applying the physical floor."""
    delta = np.asarray(model.predict(features), dtype=float)
    if delta.shape != (len(features),) or not np.isfinite(delta).all():
        raise ValueError("Expected one finite residual per simulation")
    return np.maximum(0.0, features.sim.to_numpy() + delta)


def _predict_intervals(calibrator, point_pred: np.ndarray, features: pd.DataFrame):
    sig = inspect.signature(calibrator.predict)
    if len(sig.parameters) >= 2:
        return calibrator.predict(point_pred, features)
    return calibrator.predict(point_pred)


def predict_frame(bundle: dict | str | Path, data: pd.DataFrame) -> pd.DataFrame:
    """Predict corrected concentrations and intervals on an in-memory DataFrame.

    Never load untrusted joblib files.
    """
    if not isinstance(bundle, dict):
        bundle = joblib.load(bundle)
    extras = bundle["features"]
    meta = bundle.get("metadata", {})
    feat_opts = meta.get("feature_options", {})
    out = data.copy()
    x = feature_matrix(
        out,
        extras,
        time_encoding=feat_opts.get("time_encoding", "utc"),
        interactions=feat_opts.get("interactions", False),
        weekend=feat_opts.get("weekend", False),
    )
    if "features" in meta and list(x) != meta["features"]:
        raise ValueError("Incompatible feature schema")
    out["corrected"] = corrected(bundle["model"], x)
    out["predicted_residual"] = out.corrected - out.sim
    out["lower"], out["upper"] = _predict_intervals(
        bundle["calibrator"], out.corrected.to_numpy(), x
    )
    return out


def predict_csv(
    artifact: str | Path,
    simulation: str | Path,
    timezone: str | None = None,
    *,
    scale: float | None = None,
    columns: dict | None = None,
) -> pd.DataFrame:
    """Read simulation-only CSV/Parquet in training units. Never load untrusted joblib files.

    If ``timezone``, ``scale``, or ``columns`` are omitted, defaults recorded during
    training in ``metadata["simulation_defaults"]`` are used when available.
    """
    bundle = joblib.load(artifact)
    extras = bundle["features"]
    defaults = bundle.get("metadata", {}).get("simulation_defaults", {})
    tz = timezone if timezone is not None else defaults.get("timezone")
    if not tz:
        raise ValueError("Supply timezone explicitly (not recorded in model artifact)")
    eff_scale = float(scale if scale is not None else defaults.get("scale", 1.0))
    eff_cols = columns if columns is not None else defaults.get("columns")
    opts = bundle.get("metadata", {}).get("feature_options", {})
    data = station_csv(
        simulation, "sim", tz, eff_scale, eff_cols, extras,
        solar=opts.get("time_encoding", "utc").lower() == "solar",
    )
    return predict_frame(bundle, data)
