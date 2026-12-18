"""Regression tests for the installed demo and independent validation."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import pandas as pd

from atomcorrect import compare, demo
from atomcorrect.folds import folds


class ComparisonTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = pd.MultiIndex.from_product([
            pd.date_range("2020-01-01", periods=16, freq="h", tz="UTC"),
            ["001", "002", "003", "004"],
        ], names=["time", "station_id"]).to_frame(index=False)

    def test_demo(self):
        folder = demo(self.root / "demo")
        self.assertTrue((folder / "results/report.html").is_file())
        scores = pd.read_csv(folder / "comparison/leaderboard.csv").set_index("model")
        self.assertEqual(set(scores.n), {563})
        self.assertEqual(len(scores), 4)
        self.assertAlmostEqual(scores.loc["linear", "rmse"], 7.326, places=2)
        with self.assertRaises(FileExistsError):
            demo(folder)
        with self.assertRaises(FileExistsError):
            compare(folder / "config.yaml", folder)
        out = compare(folder / "config.yaml", self.root / "cv", strategy="joint",
                      models=["linear"], n_splits=2, gap_hours=1)
        pred = pd.read_csv(out / "predictions.csv")
        self.assertEqual(pred.fold.nunique(), 4)
        self.assertFalse(pred.duplicated(["station_id", "time"]).any())
        scores = pd.read_csv(out / "leaderboard.csv").set_index("model")
        self.assertAlmostEqual(scores.loc["linear", "rmse"],
                               ((pred.linear - pred.obs) ** 2).mean() ** .5)

    def test_folds(self):
        for mode in ("time", "space", "joint"):
            seen = set()
            for tr, te in folds(self.data, mode, 2, gap_hours=int(mode != "space")):
                a, b = self.data[tr], self.data[te]
                self.assertFalse(seen.intersection(b.index))
                seen.update(b.index)
                if mode != "time":
                    self.assertTrue(set(a.station_id).isdisjoint(b.station_id))
                if mode != "space":
                    self.assertGreater(b.time.min() - a.time.max(), pd.Timedelta(hours=1))
            self.assertEqual(len(seen), 64 if mode == "space" else 40)

    def test_buffer(self):
        path = self.root / "sites.csv"
        path.write_text("station_id,lat,lon\n001,0,0\n002,0,0.005\n003,0,1\n004,0,2\n")
        for tr, te in folds(self.data, "space", 4, stations=path, buffer_km=1):
            if self.data[te].station_id.iloc[0] in ("001", "002"):
                self.assertEqual(set(self.data[tr].station_id), {"003", "004"})
        for options in (dict(n_splits=1), dict(gap_hours=-1), dict(buffer_km=2)):
            with self.assertRaises(ValueError):
                list(folds(self.data, "joint", **options))
