"""Station locations and meteorological wind sectors."""

import numpy as np
import pandas as pd
from matplotlib.axes import Axes

from ._common import INK, SEQUENTIAL, UNIT, axes, limits, paired


def spatial_bias(
    data: pd.DataFrame, model="sim", *, limit=None, unit=UNIT, labels=False, ax=None
) -> Axes:
    """Station mean bias in geographic coordinates, without spatial interpolation."""
    f = paired(data, ["obs", model, "lat", "lon"])
    if (
        "station_id" not in f
        or f.station_id.isna().any()
        or (f.lat.abs() > 90).any()
        or (f.lon.abs() > 180).any()
    ):
        raise ValueError("Invalid station coordinates or ID")
    sites = f.groupby("station_id")
    if (sites[["lat", "lon"]].nunique() > 1).any().any():
        raise ValueError("Station coordinates must be fixed")
    g = sites[["lat", "lon", model, "obs"]].mean()
    mb = g[model] - g.obs
    ax = axes(ax, f"Site bias  ·  {model}")
    dots = ax.scatter(
        g.lon, g.lat, c=mb, s=140, edgecolors=INK, linewidth=0.6, **limits(mb, limit)
    )
    if labels:
        for sid, row in g.iterrows():
            ax.annotate(
                str(sid),
                (row.lon, row.lat),
                xytext=(7, 5),
                textcoords="offset points",
                fontsize=8,
            )
    ax.set(xlabel="Longitude (°)", ylabel="Latitude (°)")
    ax.ticklabel_format(useOffset=False)
    ax.margins(0.15)
    ax.figure.colorbar(dots, ax=ax, label=f"MB ({unit})", shrink=0.8)
    return ax


def wind_bins(
    data: pd.DataFrame,
    value="obs",
    *,
    edges=(0, 1, 2, 3, 4, 6, 8, 12),
    sectors=16,
    min_count=5,
):
    """Return speed-by-direction means and counts. Calm, overflow and sparse cells are excluded from means."""
    edges = np.asarray(edges, float)
    if (
        edges.ndim != 1
        or len(edges) < 2
        or not np.isfinite(edges).all()
        or edges[0] < 0
        or (np.diff(edges) <= 0).any()
        or not isinstance(sectors, int)
        or sectors < 4
        or min_count < 1
    ):
        raise ValueError("Invalid wind bins")
    f = paired(data, ["ws", "wd", value])
    if (f.ws < 0).any() or not f.wd.between(0, 360).all():
        raise ValueError("Expected nonnegative speed and wind direction in [0,360]")
    f = f[f.ws > 0]
    step = 360 / sectors
    direction = (f.wd + step / 2) % 360

    def hist(weights):
        return np.histogram2d(
            f.ws,
            direction,
            bins=[edges, np.linspace(0, 360, sectors + 1)],
            weights=weights,
        )[0]

    counts = hist(None)
    return np.divide(
        hist(f[value]),
        counts,
        out=np.full_like(counts, np.nan),
        where=counts >= min_count,
    ), counts


def wind_polar(
    data: pd.DataFrame,
    value="obs",
    *,
    edges=(0, 1, 2, 3, 4, 6, 8, 12),
    sectors=16,
    min_count=5,
    unit=UNIT,
    ax=None,
) -> Axes:
    """Mean by wind-from sector and speed in m/s, clockwise from north."""
    means, _ = wind_bins(data, value, edges=edges, sectors=sectors, min_count=min_count)
    if np.isnan(means).all():
        raise ValueError("No populated wind sectors")
    ax = axes(ax, f"Mean {value}  ·  wind speed (m/s)", True)
    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)
    ax.set_xticks(
        np.arange(8) * np.pi / 4, ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    )
    ax.grid(False)
    ax.set_ylim(0, edges[-1])
    im = ax.pcolormesh(
        np.linspace(0, 2 * np.pi, sectors + 1) - np.pi / sectors,
        edges,
        means,
        cmap=SEQUENTIAL,
        edgecolors="white",
        linewidth=0.45,
    )
    ax.figure.colorbar(im, ax=ax, label=unit, shrink=0.72, pad=0.12)
    return ax
