import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

from atomcorrect import plot


@pytest.fixture
def frame():
    t = pd.date_range("2024-02-28", periods=72, freq="h", tz="UTC")
    y = np.arange(len(t), dtype=float)
    return pd.DataFrame(
        {
            "obs": y,
            "sim": 0.5 * y + 3,
            "corrected": 1.1 * y,
            "time": t,
            "station_id": "001",
            "wd": y * 5,
            "ws": 1.5,
            "lat": 45.0,
            "lon": 12.0,
        }
    )


@pytest.fixture(autouse=True)
def close_figures():
    yield
    plt.close("all")


def test_geometry(frame):
    frame.loc[0, "sim"] = np.nan
    frame.loc[1, "corrected"] = np.inf
    s = plot.skill_table(frame)
    assert list(s.n) == [70, 70]
    np.testing.assert_allclose(s.sd_ratio, [0.5, 1.1])
    np.testing.assert_allclose(s.rmse, np.hypot(s.signed_crmsd, s.mb))
    assert s.signed_crmsd.iloc[0] < 0 < s.signed_crmsd.iloc[1]
    frame["sim"] = -frame.obs
    assert plot.taylor(frame).get_thetamax() == pytest.approx(180)
    with pytest.raises(ValueError, match="constant"):
        plot.taylor(frame.assign(sim=1))


def test_exact_lags(frame):
    a = frame.iloc[[0, 1, 3]]
    b = a.assign(station_id="002")
    stats = plot.lag_table(pd.concat([a, b]), max_lag=4)
    assert stats.n.tolist() == [2, 2, 2, 0]
    assert len(plot.episode(a).lines) == 6
    with pytest.raises(ValueError, match="duplicate"):
        plot.diurnal_cycle(pd.concat([a, a]))


def test_wind_wrap(frame):
    f = frame.head(5).assign(wd=[359, 0, 360, 90, 180], ws=[1, 1, 1, 2, 0])
    m, n = plot.wind_bins(f, edges=[0, 1, 2], sectors=8, min_count=2)
    assert n.sum() == 4 and n[1, 0] == 3 and n[1, 2] == 1
    assert m[1, 0] == 1 and np.isnan(m[1, 2])
    with pytest.raises(ValueError):
        plot.wind_bins(f.assign(wd=361))


def test_calendar(frame):
    ax = plot.pollution_calendar(frame, 2024)
    values = ax.collections[0].get_array().reshape(12, 31)
    assert values[1, 28] == pytest.approx(35.5)
    assert np.ma.is_masked(values[1, 29])
    with pytest.raises(ValueError, match="complete"):
        plot.pollution_calendar(frame.head(19), 2024)
    hourly = plot.diurnal_cycle(frame, timezone="Asia/Shanghai")
    assert hourly.lines[0].get_ydata()[8] == pytest.approx(24)


def test_validation(frame):
    with pytest.raises(ValueError, match="fixed"):
        plot.spatial_bias(frame.assign(lat=frame.obs))
    with pytest.raises(ValueError, match="Missing"):
        plot.target(frame.drop(columns="obs"))
    with pytest.raises(ValueError, match="polar"):
        plot.taylor(frame, ax=plt.subplots()[1])
    with pytest.raises(ValueError, match="timezone"):
        plot.hourly_bias(frame.assign(time=frame.time.dt.tz_localize(None)))


@pytest.mark.parametrize(
    "name",
    [
        "taylor",
        "target",
        "conditional_quantiles",
        "quantile_bias",
        "diurnal_cycle",
        "hourly_bias",
        "episode",
        "residual_acf",
        "month_hour",
        "pollution_calendar",
        "spatial_bias",
        "wind_polar",
    ],
)
def test_render(name, frame, tmp_path):
    fig = plt.figure()
    ax = fig.add_subplot(
        projection="polar" if name in ("taylor", "wind_polar") else None
    )
    kwargs = (
        {"year": 2024}
        if name == "pollution_calendar"
        else {"min_count": 1}
        if name == "wind_polar"
        else {}
    )
    assert getattr(plot, name)(frame, ax=ax, **kwargs) is ax
    p = tmp_path / "figure.svg"
    fig.savefig(p)
    assert "<svg" in p.read_text(encoding="utf-8")
