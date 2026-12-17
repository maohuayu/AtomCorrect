"""Rebuild the public gallery using only generated observations and simulations."""

from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
import yaml
from generate_demo import generate

from atomcorrect import SplitConformal, metrics, predict_csv, run

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "docs" / "assets"


def benchmark(root: Path):
    generate(root)
    cfg = yaml.safe_load((HERE / "config.yaml").read_text())
    rows = []
    for name in ("mean_bias", "linear", "random_forest"):
        cfg.update(model=name, output=name)
        config = root / "config.yaml"
        config.write_text(yaml.safe_dump(cfg))
        out = run(config)
        table = pd.read_csv(out / "metrics.csv", dtype={"label": str})
        overall = table[table.group == "overall"].set_index("method")
        if not rows:
            rows.append(overall.loc["raw"].rename("raw"))
        rows.append(overall.loc["corrected"].rename(name))
    scores = pd.DataFrame(rows).drop(columns=["group", "label"])
    base = root / "linear"
    data = pd.read_csv(
        base / "aligned_data.csv", dtype={"station_id": str}, parse_dates=["time"]
    )
    pred = predict_csv(base / "model.joblib", root / "simulation.csv", "UTC")
    data = data.merge(
        pred[["station_id", "time", "corrected", "lower", "upper"]],
        validate="one_to_one",
    )
    cal = data[data.split == "calibration"]
    test = data[data.split == "test"]
    curve = []
    for level in (0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95, 0.99):
        interval = SplitConformal(level).fit(cal.obs, cal.corrected)
        m = metrics(test.obs, test.corrected, *interval.predict(test.corrected))
        curve.append([level, m["picp"], m["mpiw"], m["interval_n"]])
    return (
        scores,
        test,
        pd.DataFrame(curve, columns=["target", "picp", "mpiw", "n"]),
        base,
    )


if __name__ == "__main__":
    from gallery import draw

    with TemporaryDirectory() as temp:
        scores, test, curve, base = benchmark(Path(temp))
        print(scores.to_string())
        ASSETS.mkdir(exist_ok=True, parents=True)
        scores.to_csv(
            ASSETS / "benchmark.csv", index_label="model", float_format="%.8f"
        )
        curve.to_csv(ASSETS / "calibration.csv", index=False, float_format="%.8f")
        draw(ASSETS, scores, test, curve, base)
