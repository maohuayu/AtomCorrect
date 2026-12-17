"""Prediction with a trusted, version-compatible AtomCorrect artifact."""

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
    return np.maximum(0, features.sim.to_numpy() + delta)


def predict_csv(
    artifact: str | Path,
    simulation: str | Path,
    timezone: str,
    *,
    scale: float = 1.0,
    columns: dict | None = None,
) -> pd.DataFrame:
    """Read simulation-only CSV in training units. Never load untrusted joblib files."""
    bundle = joblib.load(artifact)
    extras = bundle["features"]
    data = station_csv(simulation, "sim", timezone, scale, columns, extras)
    x = feature_matrix(data, extras)
    if list(x) != bundle["metadata"]["features"]:
        raise ValueError("Incompatible feature schema")
    data["corrected"] = corrected(bundle["model"], x)
    data["predicted_residual"] = data.corrected - data.sim
    data["lower"], data["upper"] = bundle["calibrator"].predict(data.corrected)
    return data
