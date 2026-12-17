"""Paired day resampling and figures from benchmark outputs."""

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.dates import DateFormatter

INK = "#102f49"
TEAL = "#007e75"
BLUE = "#5279a7"
CLAY = "#bc512f"
METHODS = {
    "mean_bias": ("Mean bias", BLUE),
    "linear": ("Linear", TEAL),
    "random_forest": ("Forest", CLAY),
}
SCENARIOS = {"time": "Time", "space": "Space", "joint": "Joint"}


def bootstrap(test):
    """Keep all sites and predictions together when resampling UTC days."""
    errors = test[["raw", *METHODS]].sub(test.obs, axis=0) ** 2
    day = errors.groupby(test.time.dt.floor("D"))
    sums = day.sum().values
    n = day.size().values
    indices = np.random.default_rng(42).integers(len(n), size=(2000, len(n)))
    rmse = np.sqrt(sums[indices].sum(axis=1) / n[indices].sum(axis=1)[:, None])
    lo, hi = np.quantile(rmse[:, 1:] - rmse[:, [0]], [0.025, 0.975], axis=0)
    actual = np.sqrt(errors.mean())
    return pd.DataFrame(
        {
            "model": list(METHODS),
            "days": len(n),
            "delta": actual.iloc[1:].values - actual.raw,
            "low": lo,
            "high": hi,
        }
    )


def report(folder):
    def read(name):
        return pd.read_csv(
            folder / f"{name}.csv.gz", parse_dates=["time"], dtype={"station_id": str}
        )

    table = pd.concat(
        [bootstrap(read(k)).assign(scenario=k) for k in SCENARIOS], ignore_index=True
    )
    table.to_csv(folder / "paired_rmse.csv", index=False, float_format="%.8f")
    test = read("time")
    daily = test.groupby(test.time.dt.floor("D"))[["obs", "raw", "linear"]].mean()
    daily.to_csv(folder / "march_means.csv", float_format="%.8f")
    with plt.rc_context(
        {
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.edgecolor": "#c8d3de",
            "axes.labelcolor": INK,
            "xtick.color": INK,
            "ytick.color": INK,
            "text.color": INK,
            "legend.frameon": False,
            "font.size": 10,
        }
    ):
        fig, (ax, b) = plt.subplots(
            1,
            2,
            figsize=(11, 4.6),
            layout="constrained",
            gridspec_kw={"width_ratios": [1.25, 1]},
        )
        fig.suptitle(
            "California PM₂.₅    /    EPA EQUATES   •   AQS and CMAQ v5.3.2",
            weight="bold",
            fontsize=15,
            x=0.016,
            ha="left",
        )
        for a, title in [
            (ax, "March 2019   ·   daily means of paired hours"),
            (b, "RMSE change from raw CMAQ"),
        ]:
            a.set_title(title, loc="left", fontsize=11, pad=14, weight="bold")
            a.set_axisbelow(True)
            a.grid(color="#e4ebf0", lw=0.75)
        for key, label, c in [
            ("obs", "AQS", INK),
            ("raw", "CMAQ", BLUE),
            ("linear", "Linear", TEAL),
        ]:
            ax.plot(
                daily.index,
                daily[key],
                label=label,
                color=c,
                ls="--" if key == "raw" else "-",
                lw=1.9,
                marker=".",
                ms=5,
            )
        ax.set_xticks(daily.index[::5])
        ax.xaxis.set_major_formatter(DateFormatter("%d"))
        ax.set(
            xlabel="March day (UTC)",
            ylabel="PM₂.₅ (µg m⁻³)",
            ylim=(0, daily.max().max() * 1.25),
        )
        ax.legend(ncol=3, loc="upper left", fontsize=9)
        b.axvline(0, lw=1, color=INK)
        for i, (m, (name, color)) in enumerate(METHODS.items()):
            v = table[table.model == m]
            y = np.arange(3) + (i - 1) * 0.22
            b.hlines(y, v.low, v.high, color=color, lw=2)
            b.scatter(v.delta, y, s=45, color=color, label=name, zorder=3)
        b.set(
            yticks=range(3),
            yticklabels=list(SCENARIOS.values()),
            ylim=(2.45, -0.75),
            xlabel="ΔRMSE (µg m⁻³)   ·   negative favours correction",
        )
        b.legend(
            ncol=3, loc="upper center", fontsize=9, columnspacing=0.8, handletextpad=0.2
        )
        fig.supxlabel(
            "Q1 2019    /    Whiskers show 2.5–97.5 percentiles of 2,000 paired UTC-day resamples.",
            fontsize=9,
            x=0.015,
            ha="left",
            color=BLUE,
        )
        fig.savefig(folder / "equates.png", dpi=175)
        plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    report(parser.parse_args().folder)
