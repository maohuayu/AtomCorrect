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


def air_metrics(observed, predicted, lower=None, upper=None) -> dict:
    """Paired concentration metrics plus Willmott d, factors and error components."""
    out = metrics(observed, predicted, lower, upper)
    y, p = np.asarray(observed, float), np.asarray(predicted, float)
    mask = np.isfinite(y) & np.isfinite(p)
    y, p = y[mask], p[mask]
    if (y < 0).any() or (p < 0).any():
        raise ValueError("Concentrations must be nonnegative")
    e = p - y
    denom = np.sum((np.abs(p - y.mean()) + np.abs(y - y.mean())) ** 2)
    pos = y > 0
    nonzero = (p + y) > 0
    ratios = p[pos] / y[pos]
    frac = 200 * e[nonzero] / (p + y)[nonzero]
    out.update(
        ioa=1 - np.sum(e**2) / denom if denom else np.nan,
        fac2=np.mean((ratios >= 0.5) & (ratios <= 2)) if pos.any() else np.nan,
        fac2_n=int(pos.sum()),
        nme_pct=100 * np.abs(e).sum() / y.sum() if y.sum() else np.nan,
        mfb_pct=frac.mean() if frac.size else np.nan,
        mfe_pct=np.abs(frac).mean() if frac.size else np.nan,
        fractional_n=len(frac),
        crmse=np.std(e),
    )
    # Least-squares projection of predictions onto observations (evaluation only).
    centered = y - y.mean()
    if np.ptp(y) > 0:
        fitted = p.mean() + centered * (
            (centered @ (p - p.mean())) / (centered @ centered)
        )
        out.update(
            systematic_rmse=np.sqrt(np.mean((fitted - y) ** 2)),
            unsystematic_rmse=np.sqrt(np.mean((p - fitted) ** 2)),
        )
    else:
        out.update(systematic_rmse=np.nan, unsystematic_rmse=np.nan)
    return out


def event_scores(observed, predicted, threshold: float) -> dict:
    """Binary exceedance scores on paired valid days, including equality."""
    y, p = np.asarray(observed, float), np.asarray(predicted, float)
    if y.ndim != 1 or p.shape != y.shape or not np.isfinite(threshold) or threshold < 0:
        raise ValueError("Invalid paired vectors or threshold")
    valid = np.isfinite(y) & np.isfinite(p)
    a, b = y[valid] >= threshold, p[valid] >= threshold
    h, m, f = [int(x.sum()) for x in (a & b, a & ~b, ~a & b)]
    return {
        "days": len(a),
        "hits": h,
        "misses": m,
        "false_alarms": f,
        "correct_negatives": len(a) - h - m - f,
        "pod": h / (h + m) if h + m else np.nan,
        "far": f / (h + f) if h + f else np.nan,
        "csi": h / (h + m + f) if h + m + f else np.nan,
    }
