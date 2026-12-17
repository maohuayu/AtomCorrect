"""Local-time cycles, station episodes and gap-aware residual correlations."""

import calendar

import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.dates import DateFormatter

from ._common import INK, SEQUENTIAL, UNIT, axes, colour, limits, timed
from .skill import MODELS


def diurnal_cycle(
    data: pd.DataFrame, models=MODELS, *, timezone="UTC", unit=UNIT, ax=None
) -> Axes:
    """Mean by local hour over common station records."""
    cols = ["obs", *models]
    f = timed(data, cols, timezone)
    means = f.groupby(f.time.dt.hour)[cols].mean().reindex(range(24))
    ax = axes(ax, "Mean diurnal cycle")
    for i, col in enumerate(cols):
        ax.plot(
            means.index,
            means[col],
            ".-",
            color=INK if not i else colour(i - 1),
            label=col,
            lw=2,
        )
    ax.set(xlabel=f"Hour ({timezone})", ylabel=unit, xticks=range(0, 24, 3))
    ax.legend(frameon=False, ncol=3, fontsize=9)
    return ax


def month_hour(
    data: pd.DataFrame, model="sim", *, timezone="UTC", unit=UNIT, limit=None, ax=None
) -> Axes:
    """Mean model minus observation by month and hour across years."""
    f = timed(data, ["obs", model], timezone)
    m = (
        (f[model] - f.obs)
        .groupby([f.time.dt.month.rename("month"), f.time.dt.hour.rename("hour")])
        .mean()
        .unstack()
        .reindex(index=range(1, 13), columns=range(24))
    )
    ax = axes(ax, f"Monthly bias  ·  {model}")
    ax.grid(False)
    im = ax.imshow(m, aspect="auto", interpolation="nearest", **limits(m, limit))
    ax.set(
        yticks=range(12),
        yticklabels=list(calendar.month_abbr)[1:],
        xticks=range(0, 24, 3),
        xlabel=f"Hour ({timezone})",
    )
    ax.figure.colorbar(im, ax=ax, label=f"MB ({unit})", shrink=0.8)
    return ax


def _site(f, station):
    if station is not None:
        f = f[f.station_id.astype(str) == str(station)]
    if f.station_id.nunique() != 1:
        raise ValueError("Select one available station")
    return f


def pollution_calendar(
    data: pd.DataFrame,
    year: int,
    *,
    station=None,
    value="obs",
    timezone="UTC",
    min_hours=20,
    unit=UNIT,
    ax=None,
) -> Axes:
    """One site's daily mean of hourly means. Blank days fail the hours cutoff."""
    if not 1 <= min_hours <= 25:
        raise ValueError("Invalid min_hours")
    f = _site(timed(data, [value], timezone), station)
    f = f[f.time.dt.year == year]
    hourly = f.groupby([f.time.dt.date, f.time.dt.strftime("%H%z")])[value].mean()
    daily = hourly.groupby(level=0).agg(["mean", "count"])
    matrix = np.full((12, 31), np.nan)
    for date, row in daily.iterrows():
        if row["count"] >= min_hours:
            matrix[date.month - 1, date.day - 1] = row["mean"]
    if np.isnan(matrix).all():
        raise ValueError("No sufficiently complete days")
    ax = axes(ax, f"Daily {value}  ·  {f.station_id.iloc[0]}  /  {year}")
    ax.grid(False)
    im = ax.pcolormesh(
        np.arange(32) + 0.5,
        np.arange(13) + 0.5,
        matrix,
        cmap=SEQUENTIAL,
        edgecolors="white",
        linewidth=0.45,
    )
    ax.set(
        ylim=(12.5, 0.5),
        yticks=range(1, 13),
        yticklabels=list(calendar.month_abbr)[1:],
        xticks=[1, 5, 10, 15, 20, 25, 31],
        xlabel=f"Day ({timezone})",
    )
    ax.figure.colorbar(im, ax=ax, label=unit, shrink=0.8)
    return ax


def episode(
    data: pd.DataFrame,
    *,
    station=None,
    start=None,
    end=None,
    models=MODELS,
    timezone="UTC",
    unit=UNIT,
    ax=None,
) -> Axes:
    """Plot one hourly episode in [start, end). Naive boundaries use timezone."""
    cols = ["obs", *models]
    f = _site(timed(data, cols, timezone), station)

    def stamp(x):
        t = pd.Timestamp(x)
        return t.tz_localize(timezone) if t.tz is None else t.tz_convert(timezone)

    if start is not None:
        f = f[f.time >= stamp(start)]
    if end is not None:
        f = f[f.time < stamp(end)]
    if f.empty:
        raise ValueError("Empty episode")
    ax = axes(ax, f"Hourly episode  ·  {f.station_id.iloc[0]}")
    gaps = f.time.diff() > pd.Timedelta(hours=1)
    for i, col in enumerate(cols):
        for j, (_, block) in enumerate(f.groupby(gaps.cumsum())):
            ax.plot(
                block.time,
                block[col],
                color=INK if not i else colour(i - 1),
                lw=1.4,
                marker=".",
                ms=3,
                label=col if not j else None,
                ls="--" if i == 1 else "-",
            )
    ax.xaxis.set_major_formatter(DateFormatter("%d %b\n%H:%M", tz=timezone))
    ax.set(xlabel=timezone, ylabel=unit)
    ax.legend(frameon=False, ncol=3, fontsize=9)
    return ax


def lag_table(data: pd.DataFrame, models=MODELS, *, max_lag=48) -> pd.DataFrame:
    """Pooled Pearson correlation at exact within-site elapsed-hour lags."""
    if not isinstance(max_lag, int) or max_lag < 1:
        raise ValueError("max_lag must be a positive integer")
    f = timed(data, ["obs", *models], "UTC").set_index(["station_id", "time"])
    errors = f[list(models)].rsub(f.obs, axis=0)
    rows = []
    sid, t = (errors.index.get_level_values(0), errors.index.get_level_values(1))
    for h in range(1, max_lag + 1):
        idx = errors.index.get_indexer(
            pd.MultiIndex.from_arrays([sid, t - pd.Timedelta(hours=h)])
        )
        valid = idx >= 0
        row = {"lag": h, "n": int(valid.sum())}
        for model in models:
            a = errors[model].to_numpy()
            x, y = a[valid], a[idx[valid]]
            row[model] = (
                np.corrcoef(x, y)[0, 1]
                if len(x) > 1 and np.std(x) > 0 and np.std(y) > 0
                else np.nan
            )
        rows.append(row)
    return pd.DataFrame(rows).set_index("lag")


def residual_acf(data: pd.DataFrame, models=MODELS, *, max_lag=48, ax=None) -> Axes:
    """Plot exact-lag correlations. Missing times are not compressed."""
    table = lag_table(data, models, max_lag=max_lag)
    if table[list(models)].isna().all().all():
        raise ValueError("No variable lag pairs")
    ax = axes(ax, "Residual autocorrelation")
    ax.axhline(0, lw=0.8, color=INK)
    for i, name in enumerate(models):
        ax.plot(
            table.index, table[name], ".-", lw=1.6, ms=3, color=colour(i), label=name
        )
    ax.set(xlabel="Elapsed hours", ylabel="Pearson r", ylim=(-1.05, 1.05))
    ax.legend(frameon=False, ncol=2)
    return ax


def hourly_bias(
    data: pd.DataFrame, models=MODELS, *, timezone="UTC", unit=UNIT, ax=None
) -> Axes:
    """Median signed error with interquartile bands by local hour."""
    f = timed(data, ["obs", *models], timezone)
    ax = axes(ax, "Hourly error  ·  median and IQR")
    ax.axhline(0, color=INK, lw=0.8)
    for i, name in enumerate(models):
        q = (
            (f[name] - f.obs)
            .groupby(f.time.dt.hour)
            .quantile([0.25, 0.5, 0.75])
            .unstack()
            .reindex(range(24))
        )
        ax.fill_between(
            q.index, q[0.25].to_numpy(), q[0.75].to_numpy(), alpha=0.18, color=colour(i)
        )
        ax.plot(q.index, q[0.5], ".-", color=colour(i), lw=1.8, label=name)
    ax.set(
        xlabel=f"Hour ({timezone})",
        ylabel=f"Model − observation ({unit})",
        xticks=range(0, 24, 3),
    )
    ax.legend(frameon=False, ncol=2)
    return ax
