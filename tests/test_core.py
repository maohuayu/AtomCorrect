import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from atomcorrect.calibration import SplitConformal
from atomcorrect.io import align, cmaq_grid, station_csv
from atomcorrect.metrics import metrics
from atomcorrect.models import build_model
from atomcorrect.pipeline import run
from atomcorrect.validation import time_split


def test_alignment(tmp_path):
    s = tmp_path / "sim.csv"
    o = tmp_path / "obs.csv"
    s.write_text(
        "station_id,time,sim\n001,2023-01-01 00:00,20\n001,2023-01-01 01:00,30\n"
    )
    o.write_text("station_id,time,obs\n001,2023-01-01 08:00,25\n")
    a, b = station_csv(s, "sim", "UTC"), station_csv(o, "obs", "Asia/Shanghai")
    data, audit = align(a, b)
    assert audit["valid_pairs"] == 1 and audit["simulation_only_keys"] == 1
    assert data.station_id.iloc[0] == "001" and data.residual.iloc[0] == 5
    assert np.isnan(data.obs.iloc[1])


def test_duplicate_rejected(tmp_path):
    p = tmp_path / "dup.csv"
    p.write_text("station_id,time,sim\n01,2023-01-01,1\n01,2023-01-01,2\n")
    with pytest.raises(ValueError, match="Duplicate"):
        station_csv(p, "sim", "UTC")


def test_metrics():
    m = metrics([10, 20, 30], [8, 20, 34], [0, 19, 30], [10, 21, 36])
    assert m["n"] == 3 and m["mb"] == pytest.approx(2 / 3)
    assert m["rmse"] == pytest.approx(np.sqrt(20 / 3)) and m["picp"] == 1
    assert np.isnan(metrics([1, 1], [2, 2])["r2"])


def test_conformal():
    c = SplitConformal(0.8).fit(np.arange(9), np.zeros(9))
    assert c.radius_ == 7 and c.n_ == 9
    lo, hi = c.predict([2, 10])
    assert list(lo) == [0, 3] and list(hi) == [9, 17]
    with pytest.raises(ValueError, match="Insufficient"):
        SplitConformal(0.95).fit([1], [1])


def test_split():
    frame = pd.DataFrame(
        {"time": pd.date_range("2023-01-01", periods=10, freq="h", tz="UTC").repeat(3)}
    )
    frame["split"] = time_split(frame)
    assert frame.groupby("time").split.nunique().max() == 1
    assert (
        frame.loc[frame.split == "train", "time"].max()
        < frame.loc[frame.split == "calibration", "time"].min()
    )
    assert (
        frame.loc[frame.split == "calibration", "time"].max()
        < frame.loc[frame.split == "test", "time"].min()
    )


@pytest.mark.parametrize("name", ["mean_bias", "linear", "random_forest", "xgboost"])
def test_model(name):
    if name == "xgboost":
        pytest.importorskip("xgboost")
    x = pd.DataFrame({"sim": np.arange(20, dtype=float), "feature": [np.nan] * 20})
    y = np.ones(20) * 5
    m = build_model(name).fit(x, y)
    assert np.allclose(m.predict(x), 5, atol=0.1)


def test_pipeline(tmp_path):
    sys.path.insert(0, str(Path(__file__).parents[1] / "examples"))
    from generate_demo import generate

    generate(tmp_path)
    config = yaml.safe_load(
        (Path(__file__).parents[1] / "examples" / "config.yaml").read_text()
    )
    p = tmp_path / "config.yaml"
    p.write_text(yaml.safe_dump(config))
    out = run(p)
    m = pd.read_csv(out / "metrics.csv").query("group=='overall'").set_index("method")
    assert m.loc["raw", "n"] == m.loc["corrected", "n"]
    assert m.loc["corrected", "rmse"] < m.loc["raw", "rmse"]
    assert 0 <= m.loc["corrected", "picp"] <= 1
    assert (out / "report.html").exists()
    pred = pd.read_csv(out / "test_predictions.csv")
    assert (
        (pred.lower >= 0).all()
        and (pred.lower <= pred.corrected).all()
        and (pred.corrected <= pred.upper).all()
    )
    assert np.allclose(pred.corrected, pred.sim + pred.predicted_residual)
    with pytest.raises(FileExistsError):
        run(p)


def test_ioapi(tmp_path):
    xr = pytest.importorskip("xarray")
    ds = xr.Dataset(
        {
            "PM25_TOT": (
                ("TSTEP", "LAY", "ROW", "COL"),
                np.array(
                    [[[[10.0, 20.0], [30.0, 40.0]]], [[[11.0, 21.0], [31.0, 41.0]]]]
                ),
            ),
            "TFLAG": (
                ("TSTEP", "VAR", "DATE-TIME"),
                np.array([[[2023001, 0]], [[2023001, 10000]]], dtype="int32"),
            ),
        }
    )
    g = xr.Dataset(
        {
            "LAT": (
                ("TSTEP", "LAY", "ROW", "COL"),
                np.array([[[[28.0, 28.0], [29.0, 29.0]]]]),
            ),
            "LON": (
                ("TSTEP", "LAY", "ROW", "COL"),
                np.array([[[[112.0, 113.0], [112.0, 113.0]]]]),
            ),
        }
    )
    p = tmp_path / "cmaq.nc"
    q = tmp_path / "grid.nc"
    s = tmp_path / "stations.csv"
    ds.to_netcdf(p)
    g.to_netcdf(q)
    s.write_text("station_id,lat,lon\n001,28.01,112.99\n")
    df = cmaq_grid(p, q, s, "PM25_TOT", "UTC", max_distance_km=5)
    assert list(df.sim) == [20.0, 21.0] and (df.grid_col == 1).all()
    assert df.time.iloc[1].hour == 1
    ds["TFLAG"].values[0, 0, 0] = 2023366
    ds.to_netcdf(tmp_path / "bad.nc")
    with pytest.raises(ValueError, match="TFLAG"):
        cmaq_grid(tmp_path / "bad.nc", q, s, "PM25_TOT", "UTC")
