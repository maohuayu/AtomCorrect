import numpy as np
import pandas as pd
import pytest
import yaml
from sklearn.linear_model import Ridge

from atomcorrect import SplitConformal, metrics, predict_csv, run
from atomcorrect.diagnostics import summarize
from atomcorrect.validation import partition

SITES = {"calibration_stations": ["002"], "test_stations": ["003"]}


@pytest.mark.parametrize("strategy", ["space", "joint", "time"])
def test_holdouts(strategy, tmp_path):
    times = pd.date_range("2024-01-01", periods=100, freq="h")
    df = pd.MultiIndex.from_product(
        [["001", "002", "003"], times], names=["station_id", "time"]
    ).to_frame(index=False)
    df["sim"] = np.arange(len(df)) % 19
    df["obs"] = df.sim + 3
    split = {"strategy": strategy, **(SITES if strategy != "time" else {})}
    labels = partition(df, **split)
    kept = df.loc[labels != "excluded"]
    if strategy != "time":
        assert labels.groupby(kept.station_id).nunique().max() == 1
    if strategy != "space":
        assert labels.groupby(kept.time).nunique().max() == 1
    assert (labels == "excluded").sum() == (200 if strategy == "joint" else 0)
    df.drop(columns="obs").to_csv(tmp_path / "s.csv", index=False)
    cfg = {
        "simulation": {"path": "s.csv", "timezone": "UTC"},
        "observation": {"path": "o.csv", "timezone": "UTC"},
        "split": split,
    }
    results = []
    for j in range(2):
        df.loc[labels == "test", "obs"] += j * 100
        df.to_csv(tmp_path / "o.csv", index=False)
        cfg["output"] = str(j)
        p = tmp_path / "config.yaml"
        p.write_text(yaml.safe_dump(cfg))
        est = Ridge()
        out = run(p, estimator=est)
        assert not hasattr(est, "coef_")
        pred = pd.read_csv(
            out / "test_predictions.csv",
            dtype={"station_id": str},
            parse_dates=["time"],
        )
        independent = predict_csv(out / "model.joblib", tmp_path / "s.csv", "UTC")
        cols = ["corrected", "lower", "upper"]
        matched = pred[["station_id", "time"]].merge(independent, validate="one_to_one")
        np.testing.assert_allclose(pred[cols], matched[cols])
        results.append(pred[cols])
    pd.testing.assert_frame_equal(*results)


@pytest.mark.parametrize("sites", [["002"], ["009"], [3], []])
def test_reject_invalid_holdouts(sites):
    with pytest.raises(ValueError):
        partition(
            pd.DataFrame({"station_id": ["001", "002", "003"]}),
            "space",
            calibration_stations=["002"],
            test_stations=sites,
        )


def test_episode_breaks():
    time = pd.date_range(
        "2023-02-27", periods=4 * 24 * 2, freq="30min", tz="Asia/Kathmandu"
    ).tz_convert("UTC")
    f = pd.DataFrame(
        {
            "time": time,
            "station_id": "001",
            "obs": 90.0,
            "sim": 80.0,
            "corrected": 88.0,
            "lower": 85.0,
            "upper": 92.0,
        }
    )
    f.loc[96:109, "obs"] = np.nan
    table, days = summarize(f, 75, "Asia/Kathmandu", 20)
    assert list(days["count"]) == [24, 24, 17, 24]
    assert days.episode.iloc[1] == "2023-02-27" and pd.isna(days.episode.iloc[2])
    assert table.query("group=='episode'").label.nunique() == 2
    assert set(table.query("group=='season'").label) == {"DJF", "MAM"}


def test_intervals():
    assert metrics([1, 2], [1, 2], [np.nan, 1], [3, 3])["interval_n"] == 1
    with pytest.raises(ValueError):
        metrics([1], [1], [3], [2])
    with pytest.raises(ValueError):
        SplitConformal(0.5).fit([1], [1]).predict([-3])


def test_cli(tmp_path, monkeypatch):
    import sys

    from atomcorrect.cli import main

    t = pd.date_range("2023-01-01", periods=100, freq="h")
    p = tmp_path / "sim.csv"
    pd.DataFrame({"station_id": "001", "time": t, "sim": 12, "obs": 10}).to_csv(
        p, index=False
    )
    config = tmp_path / "demo.yaml"
    src = {"path": "sim.csv", "timezone": "UTC"}
    config.write_text(yaml.safe_dump({"simulation": src, "observation": src}))
    monkeypatch.setattr(sys, "argv", ["atomcorrect", "run", str(config)])
    main()
    dest = tmp_path / "pred.csv"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "atomcorrect",
            "predict",
            str(tmp_path / "results/model.joblib"),
            str(p),
            str(dest),
            "--timezone",
            "UTC",
        ],
    )
    main()
    assert (pd.read_csv(dest).corrected == 10).all()
    with pytest.raises(FileExistsError):
        main()
