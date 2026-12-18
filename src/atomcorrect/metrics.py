"""Paired concentration metrics, Winkler interval score, and block bootstrap."""

import numpy as np
import pandas as pd


def winkler_score(observed, lower, upper, coverage: float = 0.9) -> float:
    """Mean Winkler interval score (proper scoring rule; lower is better)."""
    if not 0 < coverage < 1:
        raise ValueError("coverage must be in (0, 1)")
    y = np.asarray(observed, float)
    lo, hi = np.asarray(lower, float), np.asarray(upper, float)
    if y.ndim != 1 or lo.shape != y.shape or hi.shape != y.shape:
        raise ValueError("Interval lengths differ")
    mask = np.isfinite(y) & np.isfinite(lo) & np.isfinite(hi)
    if not mask.any():
        return float("nan")
    yy, ll, hh = y[mask], lo[mask], hi[mask]
    if (ll > hh).any():
        raise ValueError("Reversed interval")
    alpha = 1.0 - coverage
    width = hh - ll
    penalty = (2.0 / alpha) * (np.maximum(0.0, ll - yy) + np.maximum(0.0, yy - hh))
    return float(np.mean(width + penalty))


def metrics(
    observed, predicted, lower=None, upper=None, *, coverage: float | None = None
) -> dict[str, float | int]:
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
    sum_yy = float(np.sum(yy))
    out = {
        "n": len(yy),
        "rmse": float(np.sqrt(np.mean(e**2))),
        "mae": float(np.mean(np.abs(e))),
        "mb": float(np.mean(e)),
        "nmb_pct": float(100.0 * np.sum(e) / sum_yy) if sum_yy != 0 else np.nan,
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
        if coverage is not None:
            out["winkler"] = (
                winkler_score(y[mask], lo[mask], hi[mask], coverage=coverage)
                if mask.any()
                else np.nan
            )
    return out


def air_metrics(
    observed, predicted, lower=None, upper=None, *, coverage: float | None = None
) -> dict:
    """Paired concentration metrics plus Willmott d, factors and error components."""
    out = metrics(observed, predicted, lower, upper, coverage=coverage)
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


def paired_bootstrap(
    observed,
    baseline,
    candidate,
    *,
    timestamps=None,
    block_size: int = 24,
    n_boot: int = 1000,
    confidence: float = 0.95,
    seed: int = 42,
) -> dict[str, float | int]:
    """Moving-block bootstrap CI for paired RMSE and MAE gains (baseline - candidate).

    Positive gains mean ``candidate`` reduced error relative to ``baseline``.
    For panels pass timestamps (UTC or timezone-aware, hourly). Each circular
    block spans block_size hours across all sites, retaining gaps. Without
    timestamps, blocks count consecutive finite rows of one ordered series.
    """
    y = np.asarray(observed, float)
    b = np.asarray(baseline, float)
    c = np.asarray(candidate, float)
    if y.ndim != 1 or b.shape != y.shape or c.shape != y.shape:
        raise ValueError("Expected equal-length 1D arrays")
    if not isinstance(block_size, int) or block_size < 1:
        raise ValueError("block_size must be a positive integer")
    if not isinstance(n_boot, int) or n_boot < 10:
        raise ValueError("n_boot must be at least 10")
    if not 0 < confidence < 1:
        raise ValueError("confidence must be in (0, 1)")
    valid = np.isfinite(y) & np.isfinite(b) & np.isfinite(c)
    if not valid.any():
        raise ValueError("No common finite triples")
    yy, bb, cc = y[valid], b[valid], c[valid]
    n = len(yy)
    eb2, ec2 = (bb - yy) ** 2, (cc - yy) ** 2
    eab, eac = np.abs(bb - yy), np.abs(cc - yy)
    rmse_gain = float(np.sqrt(np.mean(eb2)) - np.sqrt(np.mean(ec2)))
    mae_gain = float(np.mean(eab) - np.mean(eac))

    errors = np.column_stack((eb2, ec2, eab, eac, np.ones(n)))
    if timestamps is not None:
        times = pd.DatetimeIndex(pd.to_datetime(timestamps, utc=True))
        if len(times) != len(y) or times.hasnans or not times.equals(times.floor("h")):
            raise ValueError("Expected one valid hourly timestamp per row")
        # Preserve empty hours without allocating a dense calendar.
        hours, groups = np.unique(
            times[valid].tz_localize(None).to_numpy("datetime64[h]").astype(np.int64),
            return_inverse=True,
        )
        hours -= hours[0]
        totals = np.zeros((len(hours), 5))
        np.add.at(totals, groups, errors)
        span = int(hours[-1]) + 1
    else:
        hours, totals, span = np.arange(n), errors, n

    L = min(block_size, span)
    if L == span:
        raise ValueError(
            "Need a time span longer than block_size to estimate uncertainty"
        )
    full, tail = divmod(span, L)
    blocks = full + bool(tail)
    rng = np.random.default_rng(seed)
    # Sum circular windows using prefix differences. Only batch-sized arrays
    # of block boundaries are materialized, never a replicate-by-row matrix.
    prefix = np.vstack((np.zeros(5), totals.cumsum(axis=0)))

    def cumulative(t):
        return (
            prefix[np.searchsorted(hours, t % span)]
            + (t // span)[..., None] * prefix[-1]
        )

    gains = np.empty((n_boot, 2))
    batch = max(1, 65536 // blocks)
    for i in range(0, n_boot, batch):
        size = min(batch, n_boot - i)
        starts = rng.integers(span, size=(size, blocks))
        ends = starts + L
        if tail:
            ends[:, -1] = starts[:, -1] + tail
        sums = (cumulative(ends) - cumulative(starts)).sum(axis=1)
        if (sums[:, 4] == 0).any():
            raise ValueError(
                "Empty bootstrap replicate: check gaps or use longer blocks"
            )
        mse_b, mse_c, mae_b, mae_c = (sums[:, :4] / sums[:, 4:]).T
        gains[i : i + size, 0] = np.sqrt(mse_b) - np.sqrt(mse_c)
        gains[i : i + size, 1] = mae_b - mae_c
    boot_rmse_gain, boot_mae_gain = gains.T
    alpha = (1.0 - confidence) / 2.0
    q = [alpha, 1.0 - alpha]
    rmse_lo, rmse_hi = np.quantile(boot_rmse_gain, q)
    mae_lo, mae_hi = np.quantile(boot_mae_gain, q)
    return {
        "n": n,
        "block_size": L,
        "rmse_gain": rmse_gain,
        "rmse_gain_low": float(rmse_lo),
        "rmse_gain_high": float(rmse_hi),
        "mae_gain": mae_gain,
        "mae_gain_low": float(mae_lo),
        "mae_gain_high": float(mae_hi),
    }
