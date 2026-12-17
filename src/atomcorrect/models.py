"""Residual regressors; all fitting occurs on the training partition."""
from sklearn.dummy import DummyRegressor
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
import numpy as np


def feature_matrix(frame, extras=()):
    x = frame[["sim", *extras]].copy()
    # Time features are deliberately UTC; local-time features can be added as inputs.
    h = frame.time.dt.hour + frame.time.dt.minute/60
    x["hour_sin"] = np.sin(2*np.pi*h/24)
    x["hour_cos"] = np.cos(2*np.pi*h/24)
    return x


def build_model(name, seed=42):
    if name == "mean_bias":
        reg = DummyRegressor(strategy="mean")
    elif name == "linear":
        reg = LinearRegression()
    elif name == "random_forest":
        reg = RandomForestRegressor(n_estimators=200, min_samples_leaf=5, random_state=seed, n_jobs=1)
    elif name == "xgboost":
        try:
            from xgboost import XGBRegressor
        except ImportError as exc:
            raise ImportError("Install atomcorrect[xgboost] to use xgboost") from exc
        reg = XGBRegressor(n_estimators=250, max_depth=4, learning_rate=0.05, random_state=seed, n_jobs=1)
    else:
        raise ValueError(f"Unknown model: {name}")
    return make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True), reg)
