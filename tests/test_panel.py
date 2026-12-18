import numpy as np
import pandas as pd
import pytest

from atomcorrect import paired_bootstrap
from atomcorrect.models import feature_matrix


def test_panel_order_and_shared_hours():
    times = pd.date_range("2023-01-01", periods=97, freq="h", tz="UTC")
    x = np.arange(97.0) % 13
    single = paired_bootstrap(x, x * 0, x / 2, timestamps=times)
    order = np.random.default_rng(7).permutation(97 * 3)
    panel = x.repeat(3)[order]
    result = paired_bootstrap(
        panel, panel * 0, panel / 2, timestamps=times.repeat(3)[order]
    )
    for key in single.keys() - {"n"}:
        assert result[key] == pytest.approx(single[key])
    with pytest.raises(ValueError, match="longer"):
        paired_bootstrap(x[:24], x[:24], x[:24], timestamps=times[:24])


def test_gaps_and_unequal_site_counts():
    hours = np.array([0, 0, 1, 3, 4, 4, 5, 6, 7, 8])
    t = pd.Timestamp("2023-01-01") + pd.to_timedelta(hours, unit="h")
    x = np.arange(len(hours), dtype=float)
    x[2] = np.nan
    result = paired_bootstrap(x, x * 0, x / 2, timestamps=t, block_size=4, n_boot=100)
    samples = []
    for a, b, c in np.random.default_rng(42).integers(9, size=(100, 3)):
        values = np.concatenate(
            [
                x[(hours - start) % 9 < length]
                for start, length in [(a, 4), (b, 4), (c, 1)]
            ]
        )
        samples.append(np.nanmean(values) / 2)
    assert result["mae_gain_low"] == pytest.approx(np.quantile(samples, 0.025))
    assert result["mae_gain_high"] == pytest.approx(np.quantile(samples, 0.975))


def test_solar_weekend_rollover():
    frame = pd.DataFrame(
        {
            "sim": [1, 1],
            "lon": [113, -113],
            "time": pd.to_datetime(["2026-12-18 18:00Z", "2026-12-19 03:00Z"]),
        }
    )
    assert feature_matrix(
        frame, time_encoding="solar", weekend=True
    ).is_weekend.tolist() == [1, 0]
