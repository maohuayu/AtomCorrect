"""Generate reproducible synthetic station-hour data; not actual CMAQ results."""

from pathlib import Path

import numpy as np
import pandas as pd


def generate(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(42)
    t = pd.date_range("2023-01-01", periods=24 * 30, freq="h")
    sim = []
    obs = []
    for i in range(4):
        hour = np.arange(len(t))
        cycle = (
            32
            + 13 * np.sin(hour / 24 * 2 * np.pi)
            + 65 * np.maximum(0, np.sin(hour / (24 * 6) * 2 * np.pi))
        )
        raw = np.maximum(1, cycle + i * 2 + rng.normal(0, 4, len(t)))
        temp = 15 + 5 * np.sin(hour / 24 * 2 * np.pi)
        truth = np.maximum(
            0, raw + 4 + 0.25 * raw + 0.8 * (temp - 15) + rng.normal(0, 7, len(t))
        )
        a = pd.DataFrame(
            {"station_id": f"{i + 1:03d}", "time": t, "sim": raw, "temperature": temp}
        )
        b = pd.DataFrame(
            {
                "station_id": f"{i + 1:03d}",
                "time": t + pd.Timedelta(hours=8),
                "obs": truth,
            }
        )
        sim.append(a)
        obs.append(b.loc[rng.random(len(t)) > 0.025])
    pd.concat(sim).to_csv(directory / "simulation.csv", index=False)
    pd.concat(obs).to_csv(directory / "observations.csv", index=False)


if __name__ == "__main__":
    generate(Path(__file__).parent)
