"""Reproduce the Q1 EPA repeated validation with the bundled offline inputs."""

import argparse
from pathlib import Path

from benchmark import load_data

from atomcorrect import compare


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    root = parser.parse_args().output
    data = load_data()
    root.mkdir(parents=True)
    data.to_csv(root / "epa.csv", index=False)
    sites = root / "sites.csv"
    data[["station_id", "lat", "lon"]].drop_duplicates().to_csv(sites, index=False)
    config = root / "epa.yaml"
    config.write_text(
        "simulation: {path: epa.csv, timezone: UTC}\n"
        "observation: {path: epa.csv, timezone: UTC}\n",
        encoding="utf-8",
    )
    for strategy in ("time", "space", "joint"):
        spatial = strategy != "time"
        compare(config, root / strategy, models=["mean_bias", "linear"],
                strategy=strategy, n_splits=3, gap_hours=0 if strategy == "space" else 24,
                stations=sites if spatial else None, buffer_km=10 if spatial else 0)


if __name__ == "__main__":
    main()
