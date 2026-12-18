"""Split, normalized heteroscedastic, and conformalized quantile (CQR) intervals."""

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline


def _finite_rank(n: int, coverage: float) -> int:
    rank = int(np.ceil((n + 1) * coverage))
    if rank > n:
        raise ValueError(
            "Insufficient calibration pairs for requested finite interval coverage"
        )
    return rank


class SplitConformal:
    """Homoscedastic split conformal absolute residual intervals."""

    def __init__(self, coverage: float = 0.9) -> None:
        if not 0 < coverage < 1:
            raise ValueError("coverage must be in (0, 1)")
        self.coverage = float(coverage)

    def fit(self, observed, predicted, features=None) -> "SplitConformal":
        """Use rank ceil((n+1) * coverage) over finite calibration pairs."""
        y, p = np.asarray(observed, float), np.asarray(predicted, float)
        if y.ndim != 1 or y.shape != p.shape:
            raise ValueError("Expected equal-length vectors")
        scores = np.sort(np.abs(y - p)[np.isfinite(y) & np.isfinite(p)])
        rank = _finite_rank(len(scores), self.coverage)
        self.radius_ = float(scores[rank - 1])
        self.n_ = len(scores)
        return self

    def predict(self, predicted, features=None):
        if not hasattr(self, "radius_"):
            raise ValueError("Calibrator is not fitted")
        p = np.asarray(predicted, float)
        if (p < 0).any():
            raise ValueError("Expected nonnegative concentration predictions")
        return np.maximum(0.0, p - self.radius_), p + self.radius_


class NormalizedConformal:
    """Heteroscedastic split conformal intervals scaled by concentration magnitude.

    Nonconformity score: ``|y - p| / (p + floor) ** power``. Produces sharper
    intervals during clean background conditions and wider intervals during severe
    pollution episodes while preserving finite-sample marginal validity under
    exchangeability.
    """

    def __init__(
        self, coverage: float = 0.9, *, floor: float = 5.0, power: float = 1.0
    ) -> None:
        if not 0 < coverage < 1:
            raise ValueError("coverage must be in (0, 1)")
        if not np.isfinite(floor) or floor <= 0:
            raise ValueError("floor must be positive and finite")
        if not np.isfinite(power) or not 0 < power <= 2:
            raise ValueError("power must be in (0, 2]")
        self.coverage = float(coverage)
        self.floor = float(floor)
        self.power = float(power)

    def _scale(self, p: np.ndarray) -> np.ndarray:
        return (np.maximum(p, 0.0) + self.floor) ** self.power

    def fit(self, observed, predicted, features=None) -> "NormalizedConformal":
        y, p = np.asarray(observed, float), np.asarray(predicted, float)
        if y.ndim != 1 or y.shape != p.shape:
            raise ValueError("Expected equal-length vectors")
        valid = np.isfinite(y) & np.isfinite(p)
        yv, pv = y[valid], p[valid]
        scores = np.sort(np.abs(yv - pv) / self._scale(pv))
        rank = _finite_rank(len(scores), self.coverage)
        self.quantile_ = float(scores[rank - 1])
        self.radius_ = float(np.mean(self.quantile_ * self._scale(pv)))
        self.n_ = len(scores)
        return self

    def predict(self, predicted, features=None):
        if not hasattr(self, "quantile_"):
            raise ValueError("Calibrator is not fitted")
        p = np.asarray(predicted, float)
        if (p < 0).any():
            raise ValueError("Expected nonnegative concentration predictions")
        half = self.quantile_ * self._scale(p)
        return np.maximum(0.0, p - half), p + half


class ConformalizedQuantile:
    """Conformalized Quantile Regression (CQR; Romano et al., 2019) on residuals.

    Fits lower (alpha/2) and upper (1 - alpha/2) conditional residual quantiles on
    the training partition, then calibrates the signed conformity margin on the
    disjoint calibration partition. Naturally adapts to both heteroscedasticity
    and right-skewed atmospheric concentration errors.
    """

    def __init__(self, coverage: float = 0.9, *, seed: int = 42, max_iter: int = 150) -> None:
        if not 0 < coverage < 1:
            raise ValueError("coverage must be in (0, 1)")
        self.coverage = float(coverage)
        self.seed = int(seed)
        self.max_iter = int(max_iter)

    def _make_qreg(self, alpha: float):
        return make_pipeline(
            SimpleImputer(strategy="median", keep_empty_features=True),
            HistGradientBoostingRegressor(
                loss="quantile",
                quantile=alpha,
                max_iter=self.max_iter,
                max_depth=4,
                learning_rate=0.05,
                min_samples_leaf=15,
                random_state=self.seed,
            ),
        )

    def fit_quantiles(self, train_features, train_observed) -> "ConformalizedQuantile":
        """Fit conditional concentration quantiles on the training partition."""
        alpha = (1.0 - self.coverage) / 2.0
        y = np.asarray(train_observed, float)
        valid = np.isfinite(y)
        if valid.sum() < 10:
            raise ValueError("At least 10 valid training rows required for CQR")
        x_tr = train_features.loc[valid] if hasattr(train_features, "loc") else train_features[valid]
        self.lower_model_ = self._make_qreg(alpha).fit(x_tr, y[valid])
        self.upper_model_ = self._make_qreg(1.0 - alpha).fit(x_tr, y[valid])
        return self

    def fit(self, observed, predicted=None, features=None) -> "ConformalizedQuantile":
        """Calibrate CQR margin on the calibration partition."""
        if not hasattr(self, "lower_model_"):
            raise ValueError("Call fit_quantiles on training data before fit on calibration data")
        if features is None:
            raise ValueError("CQR requires calibration features")
        y = np.asarray(observed, float)
        q_lo = np.asarray(self.lower_model_.predict(features), float)
        q_hi = np.asarray(self.upper_model_.predict(features), float)
        q_lo, q_hi = np.minimum(q_lo, q_hi), np.maximum(q_lo, q_hi)
        valid = np.isfinite(y) & np.isfinite(q_lo) & np.isfinite(q_hi)
        scores = np.sort(np.maximum(q_lo[valid] - y[valid], y[valid] - q_hi[valid]))
        rank = _finite_rank(len(scores), self.coverage)
        self.margin_ = float(scores[rank - 1])
        lo_cal = np.maximum(0.0, q_lo[valid] - self.margin_)
        hi_cal = np.maximum(lo_cal, q_hi[valid] + self.margin_)
        self.radius_ = float(np.mean(hi_cal - lo_cal) / 2.0)
        self.n_ = len(scores)
        return self

    def predict(self, predicted, features=None):
        if not hasattr(self, "margin_"):
            raise ValueError("Calibrator is not fitted")
        if features is None:
            raise ValueError("CQR prediction requires features")
        p = np.asarray(predicted, float)
        if (p < 0).any():
            raise ValueError("Expected nonnegative concentration predictions")
        q_lo = np.asarray(self.lower_model_.predict(features), float)
        q_hi = np.asarray(self.upper_model_.predict(features), float)
        q_lo, q_hi = np.minimum(q_lo, q_hi), np.maximum(q_lo, q_hi)
        lo = np.clip(q_lo - self.margin_, 0.0, p)
        hi = np.maximum(p, q_hi + self.margin_)
        return lo, hi


def build_calibrator(method: str = "split", coverage: float = 0.9, *, seed: int = 42, **kwargs):
    """Construct a conformal calibrator by name: ``split``, ``normalized``, or ``cqr``."""
    kind = method.lower()
    if kind == "split":
        return SplitConformal(coverage, **kwargs)
    if kind == "normalized":
        return NormalizedConformal(coverage, **kwargs)
    if kind == "cqr":
        return ConformalizedQuantile(coverage, seed=seed, **kwargs)
    raise ValueError(f"Unknown calibration method: {method}")
