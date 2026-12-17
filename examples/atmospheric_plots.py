"""Rebuild the diagnostic gallery using only synthetic inputs."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from generate_demo import generate

from atomcorrect import plot, run

HERE = Path(__file__).resolve().parent


def synthetic_year():
    """Fictional sites, wind and concentrations for visual checks only."""
    rng = np.random.default_rng(42)
    t = pd.date_range("2024-01-01", periods=366 * 24, freq="h", tz="UTC")
    wd = rng.uniform(0, 360, len(t))
    ws = rng.weibull(2, len(t)) * 3.6
    season = np.cos(2 * np.pi * t.day_of_year / 366)
    rush = np.cos(2 * np.pi * (t.hour - 8) / 12)
    plume = (
        42
        * np.maximum(0, np.cos(np.deg2rad(wd - 135))) ** 4
        * np.exp(-(((ws - 3) / 2) ** 2))
    )
    obs = np.maximum(
        1,
        34
        + 14 * season
        + 6 * rush
        + plume
        + np.repeat(rng.normal(0, 7, 366), 24)
        + rng.normal(0, 3, len(t)),
    )
    sites = []
    for j in range(16):
        lon = 10 + j % 4 * 0.2 + rng.uniform(-0.075, 0.075)
        lat = 45 + j // 4 * 0.16 + rng.uniform(-0.07, 0.07)
        bias = (
            (lon - 10.3) * 33
            + 5 * season
            + 8 * rush * season
            + rng.normal(0, 3, len(t))
        )
        sites.append(
            pd.DataFrame(
                {
                    "time": t,
                    "station_id": f"S{j + 1:02}",
                    "obs": obs,
                    "sim": np.maximum(0, obs + bias),
                    "lat": lat,
                    "lon": lon,
                    "wd": wd,
                    "ws": ws,
                }
            )
        )
    return pd.concat(sites, ignore_index=True)


def plate(path, title, subtitle, panels):
    fig = plt.figure(figsize=(11, 8.6), layout="constrained")
    fig.suptitle(
        title + "    /    " + subtitle, fontsize=15, weight="bold", color="#112f49"
    )
    for i, (fn, data, kwargs) in enumerate(panels):
        ax = fig.add_subplot(
            2,
            2,
            i + 1,
            projection="polar" if fn in (plot.wind_polar, plot.taylor) else None,
        )
        fn(data, ax=ax, **kwargs)
    fig.savefig(path, dpi=165, facecolor="white")
    plt.close(fig)


def main(folder):
    folder.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as d:
        root = Path(d)
        generate(root)
        cfg = root / "config.yaml"
        cfg.write_bytes((HERE / "config.yaml").read_bytes())
        test = pd.read_csv(
            run(cfg) / "test_predictions.csv",
            dtype={"station_id": str},
            parse_dates=["time"],
        )
    plate(
        folder / "skill.png",
        "Model diagnostics",
        "Synthetic PM₂.₅   •   563 test pairs",
        [
            (fn, test, {})
            for fn in (
                plot.taylor,
                plot.target,
                plot.quantile_bias,
                plot.conditional_quantiles,
            )
        ],
    )
    year = synthetic_year()
    site = year[year.station_id == "S01"]
    zone = "Asia/Shanghai"
    plate(
        folder / "cycles.png",
        "Time structure",
        "Synthetic PM₂.₅   •   January test block",
        [
            (
                plot.episode,
                test,
                {
                    "station": "001",
                    "start": "2023-01-26",
                    "end": "2023-01-28",
                    "timezone": zone,
                },
            ),
            (plot.diurnal_cycle, test, {"timezone": zone}),
            (plot.residual_acf, test, {}),
            (plot.hourly_bias, test, {"timezone": zone}),
        ],
    )
    plate(
        folder / "field.png",
        "Spatial and seasonal patterns",
        "Synthetic fields   •   2024",
        [
            (plot.spatial_bias, year, {"labels": True}),
            (plot.wind_polar, site, {}),
            (plot.pollution_calendar, site, {"year": 2024}),
            (plot.month_hour, site, {}),
        ],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=HERE.parent / "docs/assets")
    main(parser.parse_args().output)
