"""Check the local GUI adapter against the station pipeline."""

import json
import runpy
from pathlib import Path

import pytest


def test_desktop_demo(tmp_path):
    module = runpy.run_path(str(Path(__file__).resolve().parents[1] / "desktop.py"))
    settings = {"demo": True, "model": "linear", "threshold": 75, "poll": "PM2.5"}
    rows = json.loads(module["experiment"](tmp_path, settings, b""))
    assert {row["method"] for row in rows} == {"raw", "corrected"}
    assert all(row["n"] == 563 for row in rows)
    for name in ["timeseries.png", "scatter.png", "test_predictions.csv", "report.html"]:
        assert (tmp_path / "results" / name).stat().st_size > 0
    with pytest.raises(ValueError, match="CSV"):
        module["experiment"](tmp_path, dict(settings, demo=False, size=0), b"")
