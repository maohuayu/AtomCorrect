"""Paper figures for the fixed synthetic PM2.5 benchmark."""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.dates import DateFormatter
from matplotlib.ticker import PercentFormatter

INK, TEAL, RAW, ALERT = "#102f49", "#008579", "#778ba6", "#cc5430"
UNIT = "µg m⁻³"
CMAP = LinearSegmentedColormap.from_list("air", ["#e2f6f3", "#4cc4b2", "#116f85", INK])


def draw(directory, scores, test, curve, base):
    with plt.rc_context(
        {
            "font.size": 10,
            "text.color": INK,
            "axes.labelcolor": INK,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.edgecolor": "#bacad6",
            "xtick.color": INK,
            "ytick.color": INK,
            "axes.titleweight": "bold",
            "axes.grid": True,
            "axes.axisbelow": True,
            "grid.color": "#e6eef2",
            "legend.frameon": False,
            "figure.constrained_layout.use": True,
        }
    ):

        def panel(title, n=1, height=3.55):
            fig, axes = plt.subplots(1, n, figsize=(9, height))
            fig.suptitle(title, fontsize=15, x=0.015, ha="left", weight="bold")
            fig.supxlabel(
                "SYNTHETIC PM₂.₅    /    JAN 2023     •     HELD-OUT HOURS",
                fontsize=8,
                color="#49637b",
                ha="left",
                x=0.015,
            )
            return fig, axes

        def save(name):
            fig.savefig(directory / (name + ".png"), dpi=210, facecolor="white")
            plt.close(fig)

        f = test.dropna(subset=["obs"])
        site = test[test.station_id == "001"].sort_values("time")
        days = pd.read_csv(base / "daily_pollution.csv", dtype={"station_id": str})
        days = days[(days.station_id == "001") & days.high_pollution]
        episode = site[
            site.time.dt.tz_convert("Asia/Shanghai")
            .dt.strftime("%Y-%m-%d")
            .isin(days.local_day)
        ]
        overview(directory, episode, scores)
        for name, frame, title in [
            ("series", site, "Hourly concentrations"),
            ("episode", episode, "High-pollution episode  ·  26–27 Jan local time"),
            ("interval", site, "90% prediction interval"),
        ]:
            fig, ax = panel(title + "   /   001", height=3.95)
            t = frame.time
            if name == "interval":
                ax.fill_between(
                    t, frame.lower, frame.upper, color="#a8e4da", label="Interval"
                )
                miss = frame.obs.notna() & ~frame.obs.between(frame.lower, frame.upper)
                ax.scatter(
                    t[miss],
                    frame.obs[miss],
                    s=23,
                    color=ALERT,
                    zorder=4,
                    label="Outside",
                )
            else:
                ax.plot(t, frame.sim, "--", lw=1.7, color=RAW, label="Raw")
            ax.plot(t, frame.corrected, color=TEAL, lw=1.9, label="Linear")
            ax.plot(
                t, frame.obs, color=INK, lw=0.85, marker=".", ms=3.6, label="Observed"
            )
            ax.set(ylabel=UNIT, xlabel="UTC")
            ax.xaxis.set_major_formatter(DateFormatter("%d %b\n%H:%M"))
            ax.margins(x=0.015)
            ax.legend(ncol=2, loc="upper right")
            save(name)

        fig, axes = panel("Observed and modelled concentrations", 2, 4.45)
        extent = (0, 180, 0, 180)
        meshes = []
        for ax, col, title in zip(axes, ["sim", "corrected"], ["Raw", "Linear"]):
            mesh = ax.hexbin(
                f.obs, f[col], extent=extent, gridsize=31, mincnt=1, cmap=CMAP
            )
            meshes.append(mesh)
            ax.plot([0, 180], [0, 180], ls="--", color=RAW, lw=1)
            ax.set(
                xlim=(0, 180),
                ylim=(0, 180),
                xlabel=f"Observed ({UNIT})",
                ylabel=f"{title} ({UNIT})",
                aspect="equal",
            )
        for mesh in meshes:
            mesh.set_clim(1, max(m.get_array().max() for m in meshes))
        fig.colorbar(mesh, ax=axes, label="Pairs per hexagon", shrink=0.8)
        save("density")

        fig, ax = panel("Signed residuals   /   563 paired hours")
        bins = np.arange(-40, 71, 2)
        for col, label, color in [("sim", "Raw", RAW), ("corrected", "Linear", TEAL)]:
            v = f.obs - f[col]
            ax.hist(v, bins=bins, histtype="stepfilled", alpha=0.23, color=color)
            ax.hist(v, bins=bins, histtype="step", lw=1.7, color=color, label=label)
        ax.axvline(0, ls=":", color=INK)
        ax.set(xlabel=f"Observation minus prediction ({UNIT})", ylabel="Count")
        ax.legend()
        save("residuals")

        fig, axes = panel("Model comparison   /   same test pairs", 3, 3.1)
        for i, (ax, key) in enumerate(zip(axes, ["rmse", "mae", "mb"])):
            ax.barh(
                range(4), scores[key], color=[RAW, "#4683a7", TEAL, INK], height=0.6
            )
            ax.set_yticks(
                range(4), ["Raw", "Mean bias", "Linear", "Forest"] if not i else []
            )
            ax.invert_yaxis()
            ax.axvline(0, color=INK, lw=0.8)
            ax.set_title(f"{key.upper()} ({UNIT})", fontsize=11)
            ax.margins(x=0.46)
            ax.grid(axis="y", visible=False)
            for j, v in enumerate(scores[key]):
                ax.annotate(
                    f"{v:.2f}",
                    (v, j),
                    xytext=(4 if v >= 0 else -4, 0),
                    textcoords="offset points",
                    ha="right" if v < 0 else "left",
                    va="center",
                    fontsize=9,
                    color=INK,
                )
        save("models")

        fig, ax = panel("Station errors   /   raw and linear")
        table = pd.read_csv(base / "metrics.csv", dtype={"label": str})
        matrix = table[table.group == "station"].pivot(
            index="label", columns="method", values=["rmse", "mae"]
        )
        matrix = matrix.loc[
            :, [(k, m) for k in ["rmse", "mae"] for m in ["raw", "corrected"]]
        ]
        ax.grid(False)
        im = ax.imshow(matrix.values, cmap=CMAP, aspect="auto", vmin=0)
        ax.set_xticks(range(4), ["Raw RMSE", "Linear RMSE", "Raw MAE", "Linear MAE"])
        ax.set_yticks(range(len(matrix)), matrix.index)
        for (i, j), v in np.ndenumerate(matrix.values):
            ax.text(
                j,
                i,
                f"{v:.2f}",
                ha="center",
                va="center",
                color="white" if v > 12 else INK,
            )
        fig.colorbar(im, ax=ax, label=UNIT)
        save("stations")

        fig, axes = panel("Interval calibration   /   linear correction", 2, 4)
        axes[0].plot([0.5, 1], [0.5, 1], "--", color=RAW, label="Ideal")
        for ax, key, label in zip(
            axes, ["picp", "mpiw"], ["Empirical coverage", f"Mean width ({UNIT})"]
        ):
            ax.plot(curve.target, curve[key], "o-", color=TEAL, lw=2, ms=5)
            ax.set(xlabel="Nominal coverage", ylabel=label)
            ax.xaxis.set_major_formatter(PercentFormatter(1))
        axes[0].yaxis.set_major_formatter(PercentFormatter(1))
        axes[0].legend()
        save("calibration")


def overview(directory, episode, scores):
    """Pair a local event with pooled test scores without conflating their samples."""
    fig = plt.figure(figsize=(11, 4.1), layout="none", facecolor="#f3f8fa")
    fig.text(0.045, 0.875, "PM₂.₅ correction", size=21, weight="bold")
    fig.text(
        0.96,
        0.89,
        "SYNTHETIC DATA    /    JAN 2023",
        size=11,
        color=TEAL,
        weight="bold",
        ha="right",
    )
    ax = fig.add_axes([0.068, 0.18, 0.515, 0.46])
    bar = fig.add_axes([0.745, 0.18, 0.206, 0.46])
    fig.text(
        0.045, 0.735, "High-pollution episode   ·   Site 001", weight="bold", size=13
    )
    fig.text(
        0.644,
        0.735,
        f"RMSE   ·   {int(scores.loc['raw', 'n'])} test pairs",
        weight="bold",
        size=13,
    )
    for a in [ax, bar]:
        a.set_facecolor("none")
        a.spines[:].set_visible(False)
        a.tick_params(length=0, pad=6, labelsize=11)
    ax.grid(axis="x", visible=False)
    t = episode.time.dt.tz_convert("Asia/Shanghai")
    ax.fill_between(t, episode.sim, episode.corrected, color="#bee9e1", alpha=0.8)
    ax.plot(t, episode.sim, "--", lw=2, color="#637d9b", label="Raw")
    ax.plot(t, episode.corrected, color=TEAL, lw=2.6, label="Linear")
    ax.plot(t, episode.obs, ".-", color=INK, lw=1, ms=5, label="Observed")
    ax.set_xticks(t.iloc[::12])
    ax.xaxis.set_major_formatter(DateFormatter("%d %b %Hh", tz=t.dt.tz))
    ax.margins(x=0.015)
    ax.legend(ncol=3, loc="upper left", bbox_to_anchor=(-0.02, -0.21), fontsize=10)
    bar.grid(False)
    for i, (key, label) in enumerate(
        zip(
            ["raw", "mean_bias", "random_forest", "linear"],
            ["Raw", "Mean bias", "Forest", "Linear"],
        )
    ):
        val = scores.loc[key, "rmse"]
        bar.barh(i, val, height=0.56, color=[RAW, "#557b9b", INK, TEAL][i])
        bar.text(-0.75, i, label, ha="right", va="center", size=11)
        bar.text(val + 0.55, i, f"{val:.2f}", va="center", weight="bold", size=11)
    bar.set(xlim=(0, 27), ylim=(3.5, -0.5), xticks=[], yticks=[])
    fig.text(
        0.96,
        0.055,
        f"Local time (UTC+8)    /    Units: {UNIT}",
        ha="right",
        color="#48617b",
        size=10,
    )
    fig.savefig(directory / "overview.png", dpi=180)
    plt.close(fig)
