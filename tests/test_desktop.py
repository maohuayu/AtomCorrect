"""Check the local GUI adapter against the station pipeline."""

import json

import pytest


def test_desktop_demo(tmp_path):
    from atomcorrect.desktop import experiment

    settings = {"demo": True, "model": "linear", "threshold": 75, "poll": "PM2.5"}
    rows = json.loads(experiment(tmp_path, settings, b""))
    assert {row["method"] for row in rows} == {"raw", "corrected"}
    assert all(row["n"] == 563 for row in rows)
    for name in [
        "timeseries.png",
        "scatter.png",
        "test_predictions.csv",
        "report.html",
    ]:
        assert (tmp_path / "results" / name).stat().st_size > 0
    with pytest.raises(ValueError, match="CSV"):
        experiment(tmp_path, dict(settings, demo=False, size=0), b"")


def test_variable_picker(tmp_path):
    import pandas as pd
    import yaml

    from atomcorrect.demo import generate
    from atomcorrect.desktop import experiment, numeric_columns

    generate(tmp_path)
    sim = pd.read_csv(tmp_path / "simulation.csv", dtype={"station_id": str})
    sim["风速,m/s"] = sim.pop("temperature")
    sim["气压"] = 1013
    sim["备注"] = "text"
    sim["obs"] = 5
    data = sim.to_csv(index=False).encode("utf-8-sig")
    assert numeric_columns(data) == ["风速,m/s", "气压"]
    settings = {
        "demo": False,
        "st": "UTC",
        "ot": "Asia/Shanghai",
        "size": len(data),
        "features": ["风速,m/s"],
        "model_params": {"alpha": 2.5},
        "model": "ridge",
        "threshold": 75,
        "poll": "PM2.5",
    }
    experiment(tmp_path, settings, data + (tmp_path / "observations.csv").read_bytes())
    cfg = yaml.safe_load((tmp_path / "config.yaml").read_text(encoding="utf-8"))
    assert cfg["features"] == ["风速,m/s"]
    assert cfg["model_params"]["alpha"] == 2.5
    with pytest.raises(ValueError, match="重复"):
        numeric_columns(b"station_id,time,sim,a,a\n")


@pytest.mark.parametrize(
    "model",
    [
        "linear",
        "ridge",
        "elastic_net",
        "huber",
        "median",
        "decision_tree",
        "random_forest",
        "extra_trees",
        "gradient_boosting",
        "hist_gbm",
        "svr",
        "mlp",
        "mean_bias",
        "xgboost",
    ],
)
def test_desktop_model_defaults(model):
    import numpy as np

    from atomcorrect.desktop_models import validated_params
    from atomcorrect.models import build_model

    if model == "xgboost":
        pytest.importorskip("xgboost")
    x = np.random.default_rng(42).normal(size=(100, 3))
    pipeline = build_model(model, params=validated_params(model, {}))
    pipeline.fit(x, x[:, 0] + x[:, 1])
    assert np.isfinite(pipeline.predict(x)).all()


@pytest.mark.parametrize(
    "params",
    [
        {"n_estimators": -1},
        {"n_estimators": 1.5},
        {"min_samples_leaf": True},
        {"max_features": float("nan")},
        {"alpha": 0.1},
    ],
)
def test_bad_parameters(params):
    from atomcorrect.desktop_models import validated_params

    with pytest.raises(ValueError):
        validated_params("random_forest", params)


def test_browser_fraction_preserves_float():
    from atomcorrect.desktop_models import validated_params

    params = validated_params("extra_trees", {"max_features": 1})
    assert isinstance(params["max_features"], float)


def test_station_chart_data(tmp_path):
    from atomcorrect.desktop import chart_data

    file = tmp_path / "test_predictions.csv"
    file.write_text(
        "station_id,time,sim,obs,corrected,lower,upper\n"
        "002,2023-01-01T01:00:00Z,5,6,7,4,8\n"
        "001,2023-01-01T01:00:00Z,2,3,4,2,6\n"
        "001,2023-01-01T08:00:00+08:00,1,,3,1,5\n",
        encoding="utf-8",
    )
    stations = chart_data(file)
    assert [name for name, _ in stations] == ["001", "002"]
    assert stations[0][1][0] == [1672531200000, 1, None, 3, 1, 5]
