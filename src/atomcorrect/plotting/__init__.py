"""Composable atmospheric diagnostics. Each plot returns a Matplotlib Axes."""

from .skill import conditional_quantiles, quantile_bias, skill_table, target, taylor
from .spatial import spatial_bias, wind_bins, wind_polar
from .temporal import (
    diurnal_cycle,
    episode,
    hourly_bias,
    lag_table,
    month_hour,
    pollution_calendar,
    residual_acf,
)

__all__ = [
    "conditional_quantiles",
    "diurnal_cycle",
    "episode",
    "hourly_bias",
    "lag_table",
    "month_hour",
    "pollution_calendar",
    "quantile_bias",
    "residual_acf",
    "skill_table",
    "spatial_bias",
    "target",
    "taylor",
    "wind_bins",
    "wind_polar",
]
