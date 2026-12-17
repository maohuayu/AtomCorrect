"""Model comparisons on the intersection of finite station-hour records."""

import numpy as np
import pandas as pd
from matplotlib.axes import Axes

from ._common import INK, UNIT, axes, colour, paired

MODELS = ("sim", "corrected")


def skill_table(data: pd.DataFrame, models=MODELS) -> pd.DataFrame:
    """Population moments, with signed centred RMS error negative for underdispersion."""
    f = paired(data, ["obs", *models])
    y = f.obs.to_numpy()
    sy = np.std(y)
    if not models or sy == 0:
        raise ValueError("Need models and variable observations")
    rows = []
    for name in models:
        p = f[name].to_numpy()
        sd = np.std(p)
        e = p - y
        centered = np.std(e)
        rows.append(
            (
                name,
                len(f),
                sd / sy,
                np.clip(np.corrcoef(y, p)[0, 1], -1, 1) if sd else np.nan,
                e.mean(),
                centered * (-1 if sd < sy else 1),
                np.sqrt(np.mean(e**2)),
            )
        )
    return pd.DataFrame(
        rows, columns=["model", "n", "sd_ratio", "r", "mb", "signed_crmsd", "rmse"]
    ).set_index("model")


def taylor(data: pd.DataFrame, models=MODELS, *, ax=None) -> Axes:
    """Normalized Taylor diagram. Radius is σ(model)/σ(obs), angle is arccos(r)."""
    s = skill_table(data, models)
    if s.r.isna().any():
        raise ValueError("Taylor correlation undefined for constant models")
    ax = axes(ax, "Taylor  ·  normalized SD", True)
    end = 180 if s.r.min() < 0 else 90
    ax.set_thetamax(end)
    ticks = [1, 0.95, 0.8, 0.6, 0.4, 0.2, 0] + (
        [-0.2, -0.4, -0.6, -0.8, -0.95, -1] if end == 180 else []
    )
    ax.set_xticks(np.arccos(ticks), [f"{r:g}" for r in ticks])
    top = 1.22 * max(1, s.sd_ratio.max())
    a, r = np.meshgrid(np.linspace(0, np.deg2rad(end), 201), np.linspace(0, top, 161))
    curves = ax.contour(
        a,
        r,
        np.sqrt(np.maximum(0, 1 + r * r - 2 * r * np.cos(a))),
        levels=[0.25, 0.5, 1, 1.5, 2],
        colors="#8ba0ab",
        linestyles="--",
        linewidths=0.8,
    )
    ax.clabel(curves, fontsize=8, fmt="%g")
    ax.set_ylim(0, top)
    ax.scatter(0, 1, marker="*", s=130, color=INK, label="obs", clip_on=False, zorder=4)
    for i, (name, row) in enumerate(s.iterrows()):
        ax.scatter(
            np.arccos(row.r),
            row.sd_ratio,
            color=colour(i),
            s=64,
            edgecolor="white",
            label=name,
            clip_on=False,
            zorder=5,
        )
    ax.legend(frameon=False, loc="upper right", fontsize=9, bbox_to_anchor=(1.04, 1.02))
    return ax


def target(data: pd.DataFrame, models=MODELS, *, unit=UNIT, ax=None) -> Axes:
    """Mean bias versus signed centred RMS error. Distance to zero equals RMSE."""
    s = skill_table(data, models)
    ax = axes(ax, "Target  ·  distance to zero = RMSE")
    lim = 1.15 * s.rmse.max() or 1.0
    theta = np.linspace(0, 2 * np.pi, 300)
    for radius in np.linspace(0, lim, 5)[1:]:
        ax.plot(
            radius * np.cos(theta),
            radius * np.sin(theta),
            ls="--",
            color="#b6c9cf",
            lw=0.8,
        )
    ax.axhline(0, color=INK, lw=0.8)
    ax.axvline(0, color=INK, lw=0.8)
    for i, (name, row) in enumerate(s.iterrows()):
        ax.scatter(
            row.signed_crmsd, row.mb, s=75, color=colour(i), label=name, zorder=5
        )
    ax.set(
        xlim=(-lim, lim),
        ylim=(-lim, lim),
        aspect="equal",
        xlabel=f"Signed centred RMSD ({unit})",
        ylabel=f"Mean bias ({unit})",
    )
    ax.legend(frameon=False, fontsize=9)
    return ax


def quantile_bias(data: pd.DataFrame, models=MODELS, *, unit=UNIT, ax=None) -> Axes:
    """Difference between model and observation marginal quantiles."""
    f = paired(data, ["obs", *models])
    ax = axes(ax, "Distribution bias")
    q = np.linspace(0.01, 0.99, 99)
    ax.axhline(0, lw=0.8, color=INK)
    for i, name in enumerate(models):
        ax.plot(
            q * 100,
            np.quantile(f[name], q) - np.quantile(f.obs, q),
            color=colour(i),
            lw=2,
            label=name,
        )
    ax.set(xlabel="Percentile", ylabel=f"Model − observed quantile ({unit})")
    ax.legend(frameon=False)
    return ax


def conditional_quantiles(
    data: pd.DataFrame, model="corrected", *, bins=10, min_count=5, unit=UNIT, ax=None
) -> Axes:
    """Observed quantiles within equal-width prediction bins, with a 1:1 line."""
    f = paired(data, ["obs", model])
    groups = f.groupby(pd.cut(f[model], bins), observed=False)
    q = groups.obs.quantile([0.1, 0.5, 0.9]).unstack().reindex(groups.size().index)
    q.loc[groups.size() < min_count] = np.nan
    if q.isna().all().all():
        raise ValueError("No bins meet min_count")
    x = groups[model].mean().to_numpy()
    ax = axes(ax, f"Observed given {model}")
    ax.plot(x, x, "--", lw=1, color=INK, label="1:1")
    ax.fill_between(
        x,
        q[0.1].to_numpy(),
        q[0.9].to_numpy(),
        color=colour(1),
        alpha=0.2,
        label="10–90%",
    )
    ax.plot(x, q[0.5], ".-", color=colour(1), lw=2, label="Median")
    ax.set(xlabel=f"Prediction ({unit})", ylabel=f"Observed ({unit})")
    ax.legend(frameon=False)
    return ax
