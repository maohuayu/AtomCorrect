"""Offline, fixed-protocol California EQUATES benchmark."""

import argparse
import gzip
import hashlib
import io
import json
import platform
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd

from atomcorrect import SplitConformal, metrics
from atomcorrect.inference import corrected
from atomcorrect.models import build_model, feature_matrix
from atomcorrect.validation import partition

HERE = Path(__file__).resolve().parent
METHODS = ("raw", "mean_bias", "linear", "random_forest")
ROLES = ["train", "calibration", "test"]


def load_data(folder=HERE / "data"):
    manifest = json.loads((folder / "manifest.json").read_text())
    parts = []
    for month in ("01", "02", "03"):
        csv = gzip.decompress((folder / f"{month}.csv.gz").read_bytes())
        if hashlib.sha256(csv).hexdigest() != manifest[month]["csv_sha256"]:
            raise ValueError(f"Checksum mismatch for {month}")
        frame = pd.read_csv(
            io.BytesIO(csv), dtype={"station_id": str}, parse_dates=["time"]
        )
        if (
            len(frame) != manifest[month]["pairs"]
            or not (frame.time.dt.strftime("%Y-%m") == "2019-" + month).all()
        ):
            raise ValueError("Unexpected month or pair count")
        parts.append(frame)
    f = (
        pd.concat(parts, ignore_index=True)
        .sort_values(["time", "station_id"])
        .reset_index(drop=True)
    )
    if (
        f.duplicated(["station_id", "time"]).any()
        or not np.isfinite(f[["sim", "obs"]]).all().all()
        or (f[["sim", "obs"]] < 0).any().any()
    ):
        raise ValueError("Invalid pairs")
    return f


def splits(f):
    """Assign whole grid cells using a stable hash independent of concentrations."""
    sites = f[["station_id", "row", "col"]].drop_duplicates()
    if sites.station_id.duplicated().any():
        raise ValueError("Station changed grid cell")

    def role(r, c):
        bucket = int(hashlib.sha256(f"{r}:{c}".encode()).hexdigest(), 16) % 5
        return ("train", "train", "train", "calibration", "test")[bucket]

    sites["role"] = [role(r, c) for r, c in zip(sites.row, sites.col)]
    spatial = partition(
        f,
        "space",
        calibration_stations=sites.loc[
            sites.role == "calibration", "station_id"
        ].tolist(),
        test_stations=sites.loc[sites.role == "test", "station_id"].tolist(),
    )
    temporal = f.time.dt.month.map({1: "train", 2: "calibration", 3: "test"})
    return {
        "time": temporal,
        "space": spatial,
        "joint": temporal.where(temporal == spatial, "excluded"),
    }


def evaluate(f, labels, methods=METHODS):
    """Fit only on training residuals, then calibrate on a disjoint block."""
    train, cal, test = [f.loc[labels == role] for role in ROLES]
    x = feature_matrix(f)
    result = test.copy()
    for name in methods:
        if name == "raw":
            result[name] = test.sim
            continue
        learner = build_model(name, seed=42)
        learner.fit(x.loc[train.index], train.obs - train.sim)
        calibrator = SplitConformal(0.9).fit(
            cal.obs, corrected(learner, x.loc[cal.index])
        )
        result[name] = corrected(learner, x.loc[test.index])
        result[name + "_lo"], result[name + "_hi"] = calibrator.predict(result[name])
    return result


def score(test, scenario):
    groups = [
        ("all", "all", test),
        ("hourly_obs", ">=35", test[test.obs >= 35]),
        ("hourly_obs", "<35", test[test.obs < 35]),
    ]
    groups.extend(("station", sid, g) for sid, g in test.groupby("station_id"))
    for group, label, g in groups:
        if g.empty:
            continue
        for model in METHODS:
            m = metrics(g.obs, g[model], g.get(model + "_lo"), g.get(model + "_hi"))
            yield {
                "scenario": scenario,
                "group": group,
                "label": label,
                "model": model,
                **m,
            }


def run(output):
    output.mkdir(exist_ok=True, parents=True)
    if any(output.iterdir()):
        raise FileExistsError("Choose an empty output directory")
    f = load_data()
    rows = []
    audit = []
    for scenario, labels in splits(f).items():
        for role, g in f.groupby(labels):
            audit.append(
                {
                    "scenario": scenario,
                    "role": role,
                    "pairs": len(g),
                    "sites": g.station_id.nunique(),
                    "cells": len(g[["row", "col"]].drop_duplicates()),
                    "start": g.time.min(),
                    "end": g.time.max(),
                }
            )
        print(scenario, flush=True)
        test = evaluate(f, labels)
        rows.extend(score(test, scenario))
        test.to_csv(
            output / f"{scenario}.csv.gz",
            index=False,
            float_format="%.10g",
            compression={"method": "gzip", "mtime": 0},
        )
    scores = pd.DataFrame(rows)
    scores.to_csv(output / "scores.csv", index=False, float_format="%.8f")
    pd.DataFrame(audit).to_csv(output / "partitions.csv", index=False)
    versions = {
        k: version(k) for k in ["numpy", "pandas", "scikit-learn", "matplotlib"]
    }
    versions["python"] = platform.python_version()
    (output / "versions.json").write_text(json.dumps(versions, indent=2) + "\n")
    print(scores[scores.group == "all"].to_string(index=False))
    return scores


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("examples/results_equates"))
    args = parser.parse_args()
    from report import report

    run(args.output)
    report(args.output)
