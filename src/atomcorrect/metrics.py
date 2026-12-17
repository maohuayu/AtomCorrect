"""Paired concentration metrics. Bias = prediction minus observation."""

import numpy as np


def metrics(observed, predicted, lower=None, upper=None) -> dict[str, float | int]:
    """Score finite point pairs and report a separate denominator for finite intervals."""
    y, p = np.asarray(observed, float), np.asarray(predicted, float)
    if y.ndim != 1 or y.shape != p.shape:
        raise ValueError("Observation/prediction must be equal-length vectors")
    valid = np.isfinite(y) & np.isfinite(p)
    if not valid.any():
        raise ValueError("No valid observation/prediction pairs")
    yy, pp = y[valid], p[valid]
    e = pp - yy
    sst = np.sum((yy - yy.mean()) ** 2)
    out = {
        "n": len(yy),
        "rmse": float(np.sqrt(np.mean(e**2))),
        "mae": float(np.mean(abs(e))),
        "mb": float(np.mean(e)),
        "nmb_pct": float(100 * sum(e) / sum(yy)) if sum(yy) != 0 else np.nan,
        "r": float(np.corrcoef(yy, pp)[0, 1])
        if len(yy) > 1 and np.std(yy) > 0 and np.std(pp) > 0
        else np.nan,
        "r2": float(1 - np.sum(e**2) / sst) if sst > 0 else np.nan,
    }
    if lower is not None or upper is not None:
        if lower is None or upper is None:
            raise ValueError("Both interval endpoints are required")
        lo, hi = np.asarray(lower, float), np.asarray(upper, float)
        if lo.shape != y.shape or hi.shape != y.shape:
            raise ValueError("Interval lengths differ")
        mask = valid & np.isfinite(lo) & np.isfinite(hi)
        if (lo[mask] > hi[mask]).any():
            raise ValueError("Reversed interval")
        out.update(
            interval_n=int(mask.sum()),
            picp=float(np.mean((lo[mask] <= y[mask]) & (y[mask] <= hi[mask])))
            if mask.any()
            else np.nan,
            mpiw=float(np.mean(hi[mask] - lo[mask])) if mask.any() else np.nan,
        )
    return out
