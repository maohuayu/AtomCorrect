"""Residual regressors and spatiotemporal feature builders; fitting occurs only on train."""

import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import (
    ExtraTreesRegressor,
    GradientBoostingRegressor,
    HistGradientBoostingRegressor,
    RandomForestRegressor,
)
from sklearn.impute import SimpleImputer
from sklearn.linear_model import (
    ElasticNet,
    HuberRegressor,
    LinearRegression,
    QuantileRegressor,
    Ridge,
)
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR
from sklearn.tree import DecisionTreeRegressor


def feature_matrix(
    frame: pd.DataFrame,
    extras=(),
    *,
    time_encoding: str = "utc",
    interactions: bool = False,
    weekend: bool = False,
) -> pd.DataFrame:
    """Build deterministic simulation-side features.

    Parameters
    ----------
    frame : DataFrame
        Must contain ``sim`` and timezone-aware ``time``, plus any ``extras``.
    extras : iterable of str
        Additional simulation-side covariates.
    time_encoding : str, default "utc"
        ``"utc"`` preserves UTC cyclic hours; ``"solar"`` uses local mean solar time
        from ``lon``; any IANA timezone name (e.g. ``"America/Los_Angeles"``)
        computes cyclic hours in local civil time (tracking DST shifts).
    interactions : bool, default False
        Include ``sim * hour_sin`` and ``sim * hour_cos`` so linear/robust models
        can represent diurnally varying multiplicative bias.
    weekend : bool, default False
        Include ``is_weekend`` (Saturday/Sunday indicator in the chosen timezone).
    """
    x = frame[["sim", *extras]].copy()
    t = frame.time
    if time_encoding.lower() == "utc":
        t_ref = t.dt.tz_convert("UTC") if t.dt.tz is not None else t
        h = t_ref.dt.hour + t_ref.dt.minute / 60.0
    elif time_encoding.lower() == "solar":
        if "lon" not in frame.columns:
            raise ValueError("time_encoding='solar' requires a 'lon' column")
        t_utc = t.dt.tz_convert("UTC") if t.dt.tz is not None else t
        lon = pd.to_numeric(frame["lon"], errors="raise")
        h = (t_utc.dt.hour + t_utc.dt.minute / 60.0 + lon / 15.0) % 24.0
        if not lon.between(-180, 180).all():
            raise ValueError("Expected longitude in [-180, 180]")
        t_ref = t_utc + pd.to_timedelta(lon / 15.0, unit="h")
    else:
        if t.dt.tz is None:
            raise ValueError("Timezone-aware timestamps required for local time_encoding")
        t_ref = t.dt.tz_convert(time_encoding)
        h = t_ref.dt.hour + t_ref.dt.minute / 60.0

    x["hour_sin"] = np.sin(2 * np.pi * h / 24.0)
    x["hour_cos"] = np.cos(2 * np.pi * h / 24.0)
    if weekend:
        x["is_weekend"] = (t_ref.dt.day_of_week >= 5).astype(float)
    if interactions:
        x["sim_hour_sin"] = x["sim"] * x["hour_sin"]
        x["sim_hour_cos"] = x["sim"] * x["hour_cos"]
    return x


def build_model(name="linear", seed=42, *, estimator=None, params=None, n_jobs=1):
    """Clone or construct a residual regressor wrapped with median imputation.

    Supported built-in names: ``mean_bias``, ``linear``, ``ridge``, ``huber``,
    ``median`` (L1 / MAE-optimal quantile regression), ``random_forest``,
    ``hist_gbm``, ``elastic_net``, ``decision_tree``, ``extra_trees``,
    ``gradient_boosting``, ``svr``, ``mlp``, and optional ``xgboost``.
    """
    from sklearn.base import clone

    kw = dict(params or {})
    imputer = SimpleImputer(strategy="median", keep_empty_features=True)
    needs_scaling = False

    if estimator is not None:
        reg = clone(estimator)
        if kw:
            reg.set_params(**kw)
    elif name == "mean_bias":
        reg = DummyRegressor(strategy="mean", **kw)
    elif name == "linear":
        reg = LinearRegression(**kw)
    elif name == "ridge":
        needs_scaling = True
        reg = Ridge(**{"alpha": 1.0, **kw})
    elif name == "huber":
        needs_scaling = True
        reg = HuberRegressor(**{"max_iter": 500, "epsilon": 1.35, **kw})
    elif name in ("median", "quantile"):
        needs_scaling = True
        reg = QuantileRegressor(
            **{"quantile": 0.5, "alpha": 0.0, "solver": "highs", **kw}
        )
    elif name == "elastic_net":
        needs_scaling = True
        reg = ElasticNet(**kw)
    elif name == "svr":
        needs_scaling = True
        reg = SVR(**kw)
    elif name == "mlp":
        needs_scaling = True
        reg = MLPRegressor(**{"hidden_layer_sizes": 64, "max_iter": 500,
                              "random_state": seed, **kw})
    elif name == "decision_tree":
        reg = DecisionTreeRegressor(**{"max_depth": 5, "min_samples_leaf": 5,
                                       "random_state": seed, **kw})
    elif name == "gradient_boosting":
        reg = GradientBoostingRegressor(**{"n_estimators": 200, "learning_rate": 0.05,
                                           "random_state": seed, **kw})
    elif name in ("random_forest", "extra_trees"):
        forest = RandomForestRegressor if name == "random_forest" else ExtraTreesRegressor
        reg = forest(
            **{
                "n_estimators": 200,
                "min_samples_leaf": 5,
                "random_state": seed,
                "n_jobs": n_jobs,
                **kw,
            }
        )
    elif name == "hist_gbm":
        reg = HistGradientBoostingRegressor(
            **{
                "max_iter": 200,
                "max_depth": 5,
                "learning_rate": 0.05,
                "min_samples_leaf": 20,
                "random_state": seed,
                **kw,
            }
        )
    elif name == "xgboost":
        try:
            from xgboost import XGBRegressor
        except ImportError as exc:
            raise ImportError("Install atomcorrect[xgboost] to use xgboost") from exc
        reg = XGBRegressor(
            **{
                "n_estimators": 250,
                "max_depth": 4,
                "learning_rate": 0.05,
                "random_state": seed,
                "n_jobs": n_jobs,
                **kw,
            }
        )
    else:
        raise ValueError(f"Unknown model: {name}")

    if needs_scaling:
        return make_pipeline(imputer, StandardScaler(), reg)
    return make_pipeline(imputer, reg)
