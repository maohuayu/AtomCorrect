"""Exercise the actual public subset and a small multi-monitor fixture."""

import importlib.util
from pathlib import Path

import numpy as np
import pytest

BASE = Path(__file__).resolve().parents[1] / "examples" / "equates"


def module(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


bench = module("benchmark")


@pytest.fixture(scope="module")
def data():
    return bench.load_data()


def test_source(tmp_path):
    src = tmp_path / "sample.csv"
    header = "SiteId,Time On,PM25_TOT_mod,PM25_TOT_ob,Row,Column,Latitude,Longitude\n"
    rows = "".join(
        f"060000001,03/15/2019 01:00,5,{obs},4,3,34,-118\n" for obs in (8, 10, -999, -1)
    )
    src.write_text("\n" * 5 + header + rows)
    f, meta = module("prepare").extract(src, "03")
    assert len(f) == 1 and f.obs.iloc[0] == 9 and f.time.iloc[0].hour == 9
    assert f.monitors.iloc[0] == 2 and meta["other_negative_obs"] == 1
    src.write_text("\n" * 5 + header + rows.replace(",5,10,", ",6,10,"))
    with pytest.raises(ValueError, match="Conflicting"):
        module("prepare").extract(src, "03")


def test_partitions(data):
    assert len(data) == 146032 and data.station_id.nunique() == 76
    for name, s in bench.splits(data).items():
        use = s != "excluded"
        block = data.loc[use].assign(role=s[use])
        if name != "time":
            assert block.groupby(["row", "col"]).role.nunique().max() == 1
            assert block.groupby("station_id").role.nunique().max() == 1
        if name != "space":
            assert block.groupby("time").role.nunique().max() == 1
        if name == "joint":
            assert (s == "test").sum() == 14409 and (~use).sum() == 96236


def test_real_linear(data):
    labels = bench.splits(data)["time"]
    a = bench.evaluate(data, labels, ["linear"])
    assert len(a) == 51172
    other = data.copy()
    other.loc[labels == "test", "obs"] += 20
    b = bench.evaluate(other, labels, ["linear"])
    for c in ["linear", "linear_lo", "linear_hi"]:
        np.testing.assert_allclose(a[c], b[c])
    assert (a.linear_lo >= 0).all() and (a.linear_hi >= a.linear).all()


def test_reference_counts_and_bootstrap(data):
    import pandas as pd

    scores = pd.read_csv(BASE / "reference/scores.csv")
    for scenario, s in bench.splits(data).items():
        part = scores[(scores.scenario == scenario) & (scores.group == "all")]
        assert set(part.model) == set(bench.METHODS)
        f = data.loc[s == "test"].copy()
        assert (part.n == len(f)).all()
        expected = part.loc[part.model == "raw", "rmse"].item()
        assert np.sqrt(((f.sim - f.obs) ** 2).mean()) == pytest.approx(expected)
    for model in bench.METHODS:
        f[model] = f.sim
    result = module("report").bootstrap(f)
    assert (result[["low", "high", "delta"]] == 0).all().all()
