"""Shared plotting primitives. Importing this module does not select a backend."""

import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.colors import LinearSegmentedColormap

INK = "#112f49"
TEAL = "#008678"
RAW = "#54769b"
PALETTE = (RAW, TEAL, "#b9502e", "#805da5", "#ad7800", "#be5580")
UNIT = "µg m⁻³"
DIVERGING = LinearSegmentedColormap.from_list(
    "bias", ["#234b88", "#58acbf", "#f5f7f3", "#f1ad68", "#ae392d"]
)
SEQUENTIAL = LinearSegmentedColormap.from_list(
    "mass", ["#e6f6ef", "#54c9ab", "#127990", INK]
)


def paired(data: pd.DataFrame, columns) -> pd.DataFrame:
    cols = list(columns)
    if not cols or len(set(cols)) != len(cols) or not data.columns.is_unique:
        raise ValueError("Expected distinct named columns")
    missing = set(cols) - set(data)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")
    values = data[cols].astype(float)
    f = data.loc[np.isfinite(values).all(axis=1)].copy().reset_index(drop=True)
    if f.empty:
        raise ValueError("No common finite pairs")
    f[cols] = f[cols].astype(float)
    return f


def timed(data, columns, timezone):
    if not {"station_id", "time"} <= set(data):
        raise ValueError("Expected station_id and time")
    f = paired(data, columns)
    t = pd.to_datetime(f.time, format="mixed")
    if t.dt.tz is None:
        raise ValueError("Use timezone-aware timestamps")
    f["time"] = t.dt.tz_convert(timezone)
    if (
        f[["station_id", "time"]].isna().any().any()
        or f.duplicated(["station_id", "time"]).any()
    ):
        raise ValueError("Missing or duplicate station/time key")
    return f.sort_values("time")


def axes(ax, title, polar=False) -> Axes:
    if ax is None:
        gui_errors: tuple[type[BaseException], ...] = (ImportError, RuntimeError, OSError)
        try:
            import tkinter

            gui_errors = (*gui_errors, tkinter.TclError)
        except ImportError:
            pass
        try:
            import matplotlib.pyplot as plt

            _, ax = plt.subplots(
                figsize=(6.2, 4.5),
                layout="constrained",
                subplot_kw={"projection": "polar"} if polar else {},
            )
        except gui_errors:
            from matplotlib.figure import Figure

            fig = Figure(figsize=(6.2, 4.5), layout="constrained")
            ax = fig.add_subplot(projection="polar" if polar else None)
    if (ax.name == "polar") != polar:
        raise ValueError("Expected polar axes" if polar else "Expected Cartesian axes")
    ax.set_title(
        title,
        loc="left",
        color=INK,
        fontsize=12,
        fontweight="bold",
        pad=20 if polar else 12,
    )
    ax.tick_params(colors=INK, labelsize=9)
    ax.set_axisbelow(True)
    ax.grid(True, color="#dce6ec", linewidth=0.7)
    if not polar:
        ax.spines[["top", "right"]].set_visible(False)
        ax.spines[["bottom", "left"]].set_color("#c4d2dc")
    return ax


def colour(i):
    return PALETTE[i % len(PALETTE)]


def limits(values, limit):
    if limit is None:
        limit = float(np.nanmax(np.abs(values))) or 1.0
    if not np.isfinite(limit) or limit <= 0:
        raise ValueError("limit must be positive")
    return {"cmap": DIVERGING, "vmin": -limit, "vmax": limit}
