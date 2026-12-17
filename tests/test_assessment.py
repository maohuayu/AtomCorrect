import sys
import zipfile

import numpy as np
import pandas as pd
import pytest
import yaml

import atomcorrect as ac
from atomcorrect.cli import main


@pytest.fixture
def panel():
    t = pd.date_range("2024-01-01", periods=96, freq="h", tz="UTC")
    y = np.repeat([10.0, 80.0, 85.0, 12.0], 24)
    y[40] = 110
    sim = y.copy()
    sim[40] = 80
    sim[43] = 100
    return pd.DataFrame(
        {
            "station_id": "001",
            "time": t,
            "obs": y,
            "sim": sim,
            "corrected": y,
            "lower": y - 2,
            "upper": y + 2,
            "temp": np.arange(96),
        }
    )


def test_air_metrics():
    s = ac.air_metrics([0, 1, 2, 0, np.nan], [0, 2, 1, 1, 0])
    assert s["fac2"] == 1 and s["fac2_n"] == 2
    assert s["fractional_n"] == 3 and s["mfb_pct"] == pytest.approx(200 / 3)
    assert s["mfe_pct"] == pytest.approx(1000 / 9)
    assert s["nme_pct"] == 100
    assert np.hypot(s["systematic_rmse"], s["unsystematic_rmse"]) == pytest.approx(
        s["rmse"]
    )
    assert np.hypot(s["crmse"], s["mb"]) == pytest.approx(s["rmse"])
    assert ac.air_metrics([1, 2], [1, 2])["ioa"] == 1
    s = ac.air_metrics([0], [0])
    for key in ["ioa", "fac2", "nme_pct", "mfb_pct", "mfe_pct", "systematic_rmse"]:
        assert np.isnan(s[key])


def test_contingency():
    s = ac.event_scores([75, 76, 0, 0, np.nan], [75, 0, 80, 0, 100], 75)
    assert (
        s["days"] == 4
        and s["far"] == s["pod"] == 0.5
        and s["csi"] == pytest.approx(1 / 3)
    )
    assert np.isnan(ac.event_scores([2], [1], 75)["far"])


def test_events(panel):
    s = ac.analyze_episodes(panel)
    ev = s["episodes"].set_index("model")
    assert ev.loc["sim", "lag_h"] == 3 and ev.loc["sim", "peak_bias"] == -10
    assert ev.loc["corrected", "days"] == 2 and ev.loc["corrected", "lag_h"] == 0
    assert set(s["phases"].phase) == {
        "pre_peak",
        "post_peak",
        "peak",
        "background",
        "recovery",
    }
    assert s["contingency"].hits.tolist() == [2, 2]
    assert len(ac.detect_episodes(panel[["station_id", "time", "obs"]])) == 4
    assert (
        ac.detect_episodes(panel.drop(index=range(24, 30))).episode.notna().sum() == 1
    )


def test_dst_and_gaps():
    t = pd.date_range("2024-11-03", periods=25, freq="h", tz="America/New_York")
    df = pd.DataFrame({"time": t, "station_id": "002", "obs": 75.0})
    gap = df.assign(time=t + pd.Timedelta(days=3))
    d = ac.detect_episodes(pd.concat([df, gap]), timezone="America/New_York")
    assert d["count"].iloc[0] == 25 and d.episode.nunique() == 2


def test_diagnostics(panel):
    panel.loc[3, "corrected"] = np.nan
    panel.loc[5, "lower"] = np.nan
    t = ac.diagnose(panel, meteorology={"temp": [10, 20]}, max_lag=2)
    assert t["quality"].common_pairs.item() == 95
    m = t["metrics"]
    assert m[m.group == "met_temp"].n.sum() == 190
    assert m[m.group == "overall"].interval_n.dropna().item() == 94
    assert m[m.group == "daily_pollution"].n.sum() == 190
    assert t["lags"].n.tolist() == [93, 92]
    with pytest.raises(ValueError, match="test rows"):
        ac.diagnose(panel.assign(split="train"))
    with pytest.raises(ValueError, match="duplicate"):
        ac.diagnose(pd.concat([panel, panel]))
    with pytest.raises(ValueError, match="bounds"):
        ac.diagnose(panel.drop(columns="lower"))


def test_report_cli(panel, tmp_path, monkeypatch):
    cfg = tmp_path / "report.yaml"
    panel.to_csv(tmp_path / "pairs.csv", index=False)
    cfg.write_text(
        yaml.safe_dump(
            {
                "predictions": "pairs.csv",
                "output": "analysis",
                "report": {"title": "<test>", "threshold": 999},
            }
        )
    )
    monkeypatch.setattr(sys, "argv", ["atomcorrect", "report", str(cfg)])
    main()
    out = tmp_path / "analysis"
    html = (out / "report.html").read_text(encoding="utf-8")
    assert "&lt;test&gt;" in html and html.count("data:image/png") == 4
    assert (out / "report.pdf").read_bytes().startswith(b"%PDF")
    with zipfile.ZipFile(out / "statistics.xlsx") as book:
        assert b"contingency" in book.read("xl/workbook.xml")
    assert len(list(out.glob("*.svg"))) == 4
    assert pd.read_csv(out / "episodes.csv").empty
    with pytest.raises(FileExistsError):
        main()


def test_experiment_report(tmp_path, panel):
    config = tmp_path / "config.yaml"
    panel.to_csv(tmp_path / "station.csv", index=False)
    src = {"path": "station.csv", "timezone": "UTC"}
    config.write_text(
        yaml.safe_dump(
            {
                "simulation": src,
                "observation": src,
                "daily_threshold": 5,
                "min_daily_hours": 8,
            }
        )
    )
    out = ac.report(config)
    assert (out / "alignment.csv").exists()
    assert (out / "phases.svg").exists()
    assert (out / "split.csv").exists()
    assert pd.read_csv(out / "quality.csv").events.item() == 1
