"""Unit and integration tests for v0.4.0 scientific, I/O, API, and CLI optimizations."""

import sys
import time

import numpy as np
import pandas as pd
import pytest
import yaml
from sklearn.linear_model import Ridge

import atomcorrect as ac
from atomcorrect.cli import main
from atomcorrect.folds import folds
from atomcorrect.io import cmaq_grid, timestamps
from atomcorrect.models import build_model, feature_matrix


def test_vectorized_timestamps_and_mixed_fallback():
    # Large batch vectorized path
    raw = pd.date_range("2020-01-01", periods=50_000, freq="h").strftime(
        "%Y-%m-%d %H:%M:%S"
    )
    t0 = time.perf_counter()
    parsed = timestamps(raw, "Asia/Shanghai")
    elapsed = time.perf_counter() - t0
    assert len(parsed) == 50_000
    assert str(parsed.tz) == "UTC"
    assert parsed[0] == pd.Timestamp("2019-12-31 16:00:00", tz="UTC")
    assert elapsed < 2.0

    # Mixed naive + offset fallback path
    mixed = ["2023-01-01 08:00:00", "2023-01-01 01:00:00+00:00"]
    out = timestamps(mixed, "Asia/Shanghai")
    assert list(out) == [
        pd.Timestamp("2023-01-01 00:00:00", tz="UTC"),
        pd.Timestamp("2023-01-01 01:00:00", tz="UTC"),
    ]

    with pytest.raises(ValueError, match="Missing timestamp"):
        timestamps(["2023-01-01 00:00", ""], "UTC")
    with pytest.raises(ValueError, match="Missing timestamp"):
        timestamps(["2023-01-01 00:00", None], "UTC")


def test_cmaq_multifile_glob_and_mcip_meteorology(tmp_path):
    xr = pytest.importorskip("xarray")
    g = xr.Dataset(
        {
            "LAT": (
                ("TSTEP", "LAY", "ROW", "COL"),
                np.array([[[[30.0, 30.0], [31.0, 31.0]]]]),
            ),
            "LON": (
                ("TSTEP", "LAY", "ROW", "COL"),
                np.array([[[[114.0, 115.0], [114.0, 115.0]]]]),
            ),
        },
        attrs={"GDTYP": 2, "XCELL": 12000.0},
    )
    grid_p = tmp_path / "GRIDCRO2D.nc"
    g.to_netcdf(grid_p)

    for day_idx, (jday, base_pm, base_temp) in enumerate(
        [(2023001, 25.0, 285.0), (2023002, 40.0, 290.0)], start=1
    ):
        conc = xr.Dataset(
            {
                "PM25_TOT": (
                    ("TSTEP", "LAY", "ROW", "COL"),
                    np.array(
                        [
                            [[[10.0, base_pm], [30.0, 40.0]]],
                            [[[11.0, base_pm + 2.0], [31.0, 41.0]]],
                        ]
                    ),
                ),
                "TFLAG": (
                    ("TSTEP", "VAR", "DATE-TIME"),
                    np.array([[[jday, 0]], [[jday, 10000]]], dtype="int32"),
                ),
            },
            attrs={"GDTYP": 2, "XCELL": 12000.0},
        )
        met = xr.Dataset(
            {
                "TEMP2": (
                    ("TSTEP", "LAY", "ROW", "COL"),
                    np.array(
                        [
                            [[[280.0, base_temp], [281.0, 282.0]]],
                            [[[280.5, base_temp + 1.0], [281.5, 282.5]]],
                        ]
                    ),
                ),
                "TFLAG": (
                    ("TSTEP", "VAR", "DATE-TIME"),
                    np.array([[[jday, 0]], [[jday, 10000]]], dtype="int32"),
                ),
            },
            attrs={"GDTYP": 2, "XCELL": 12000.0},
        )
        conc.to_netcdf(tmp_path / f"ACONC_day{day_idx}.nc")
        met.to_netcdf(tmp_path / f"METCRO2D_day{day_idx}.nc")

    sites_p = tmp_path / "stations.csv"
    sites_p.write_text("station_id,lat,lon\n001,30.01,114.99\n002,30.99,114.01\n")

    df = cmaq_grid(
        str(tmp_path / "ACONC_day*.nc"),
        grid_p,
        sites_p,
        "PM25_TOT",
        "UTC",
        max_distance_km=5,
        extra_variables=["TEMP2"],
        met_path=str(tmp_path / "METCRO2D_day*.nc"),
    )
    assert len(df) == 8
    s1 = df[df.station_id == "001"].sort_values("time")
    assert list(s1.sim) == [25.0, 27.0, 40.0, 42.0]
    assert list(s1.TEMP2) == [285.0, 286.0, 290.0, 291.0]

    # End-to-end YAML run with IOAPI + met_path + features + CQR calibration
    obs_p = tmp_path / "obs.csv"
    t_all = pd.date_range("2023-01-01", periods=24, freq="h")
    conc24 = xr.Dataset(
        {
            "PM25_TOT": (
                ("TSTEP", "LAY", "ROW", "COL"),
                np.ones((24, 1, 2, 2)) * 20.0,
            ),
            "TFLAG": (
                ("TSTEP", "VAR", "DATE-TIME"),
                np.array([[[2023001, h * 10000]] for h in range(24)], dtype="int32"),
            ),
        }
    )
    met24 = xr.Dataset(
        {
            "TEMP2": (
                ("TSTEP", "LAY", "ROW", "COL"),
                np.ones((24, 1, 2, 2)) * 290.0,
            ),
            "TFLAG": (
                ("TSTEP", "VAR", "DATE-TIME"),
                np.array([[[2023001, h * 10000]] for h in range(24)], dtype="int32"),
            ),
        }
    )
    conc24.to_netcdf(tmp_path / "c24.nc")
    met24.to_netcdf(tmp_path / "m24.nc")
    obs_rows = pd.MultiIndex.from_product(
        [["001", "002"], t_all], names=["station_id", "time"]
    ).to_frame(index=False)
    obs_rows["obs"] = 25.0
    obs_rows.to_csv(obs_p, index=False)

    cfg = tmp_path / "ioapi_met.yaml"
    cfg.write_text(
        yaml.safe_dump(
            {
                "simulation": {
                    "format": "ioapi",
                    "path": "c24.nc",
                    "met_path": "m24.nc",
                    "grid_path": "GRIDCRO2D.nc",
                    "stations_path": "stations.csv",
                    "variable": "PM25_TOT",
                    "timezone": "UTC",
                },
                "observation": {"path": "obs.csv", "timezone": "UTC"},
                "features": ["TEMP2"],
                "model": "ridge",
                "calibration": "cqr",
                "coverage": 0.8,
                "output": "out_ioapi",
            }
        )
    )
    out_dir = ac.run(cfg)
    pred = pd.read_csv(out_dir / "test_predictions.csv")
    assert np.allclose(pred.corrected, 25.0, atol=1e-2)
    assert (pred.lower <= pred.corrected).all() and (pred.corrected <= pred.upper).all()


def test_feature_encodings_and_robust_models():
    t = pd.date_range("2024-03-09", periods=72, freq="h", tz="UTC")
    df = pd.DataFrame(
        {
            "station_id": "001",
            "time": t,
            "sim": 20.0 + 10.0 * np.sin(np.arange(72) / 24 * 2 * np.pi),
            "lon": -118.25,
        }
    )
    x_local = feature_matrix(
        df, time_encoding="America/Los_Angeles", interactions=True, weekend=True
    )
    assert {
        "sim",
        "hour_sin",
        "hour_cos",
        "is_weekend",
        "sim_hour_sin",
        "sim_hour_cos",
    } <= set(x_local.columns)
    assert set(x_local["is_weekend"].unique()) == {0.0, 1.0}

    x_solar = feature_matrix(df, time_encoding="solar")
    assert not np.allclose(x_solar["hour_sin"], feature_matrix(df)["hour_sin"])

    # Robust models handle heavy-tailed outliers without pulling median predictions
    rng = np.random.default_rng(7)
    n = 120
    x_tr = pd.DataFrame({"sim": rng.uniform(5, 50, n), "empty": [np.nan] * n})
    y_tr = np.full(n, 3.0)
    y_tr[:8] = 150.0  # Extreme asymmetric pollution spikes
    for name in ("ridge", "huber", "median", "hist_gbm"):
        reg = build_model(name, seed=7).fit(x_tr, y_tr)
        preds = reg.predict(x_tr)
        assert np.isfinite(preds).all()
    # Huber and Median (L1) stay close to 3.0 despite 150.0 outliers, unlike OLS
    ols_med = np.median(build_model("linear").fit(x_tr, y_tr).predict(x_tr))
    hub_med = np.median(build_model("huber").fit(x_tr, y_tr).predict(x_tr))
    l1_med = np.median(build_model("median").fit(x_tr, y_tr).predict(x_tr))
    assert abs(hub_med - 3.0) < abs(ols_med - 3.0)
    assert abs(l1_med - 3.0) < 0.5


def test_heteroscedastic_normalized_and_cqr_calibration():
    rng = np.random.default_rng(123)
    n_tr, n_cal, n_te = 400, 200, 200
    p_all = rng.uniform(5.0, 120.0, n_tr + n_cal + n_te)
    # Noise proportional to concentration (strong heteroscedasticity)
    noise = rng.normal(0.0, 0.25 * p_all)
    y_all = np.maximum(0.0, p_all + noise)
    x_all = pd.DataFrame(
        {
            "sim": p_all,
            "hour_sin": np.zeros_like(p_all),
            "hour_cos": np.ones_like(p_all),
        }
    )

    y_tr, y_cal, y_te = (
        y_all[:n_tr],
        y_all[n_tr : n_tr + n_cal],
        y_all[n_tr + n_cal :],
    )
    p_cal, p_te = p_all[n_tr : n_tr + n_cal], p_all[n_tr + n_cal :]
    x_tr, x_cal, x_te = (
        x_all.iloc[:n_tr],
        x_all.iloc[n_tr : n_tr + n_cal],
        x_all.iloc[n_tr + n_cal :],
    )

    hom = ac.SplitConformal(0.9).fit(y_cal, p_cal)
    het = ac.NormalizedConformal(0.9, floor=5.0).fit(y_cal, p_cal)
    lo_hom, hi_hom = hom.predict(p_te)
    lo_het, hi_het = het.predict(p_te)

    # Normalized intervals widen with predicted concentration and achieve better Winkler score
    widths_het = hi_het - lo_het
    assert np.corrcoef(p_te, widths_het)[0, 1] > 0.95
    w_hom = ac.winkler_score(y_te, lo_hom, hi_hom, coverage=0.9)
    w_het = ac.winkler_score(y_te, lo_het, hi_het, coverage=0.9)
    assert w_het < w_hom

    cqr = ac.ConformalizedQuantile(0.9, seed=123).fit_quantiles(x_tr, y_tr)
    cqr.fit(y_cal, p_cal, features=x_cal)
    lo_cqr, hi_cqr = cqr.predict(p_te, features=x_te)
    assert (lo_cqr >= 0).all() and (lo_cqr <= p_te).all() and (p_te <= hi_cqr).all()
    picp_cqr = np.mean((lo_cqr <= y_te) & (y_te <= hi_cqr))
    assert 0.80 <= picp_cqr <= 0.98


def test_dataframe_api_and_grid_grouped_cv_and_bootstrap(tmp_path):
    rng = np.random.default_rng(99)
    times = pd.date_range("2024-01-01", periods=120, freq="h", tz="UTC")
    # 6 stations sharing 3 CMAQ grid cells (2 stations per cell)
    meta_sites = [
        ("001", 10, 20),
        ("002", 10, 20),
        ("003", 11, 21),
        ("004", 11, 21),
        ("005", 12, 22),
        ("006", 12, 22),
    ]
    parts = []
    for sid, r, c in meta_sites:
        sim = rng.uniform(10, 60, len(times))
        h = times.hour.to_numpy()
        # Diurnally varying multiplicative bias
        obs = np.maximum(
            0.0, sim * (1.0 + 0.25 * np.sin(2 * np.pi * h / 24.0)) + 4.0 + rng.normal(0, 2, len(times))
        )
        parts.append(
            pd.DataFrame(
                {
                    "station_id": sid,
                    "time": times,
                    "sim": sim,
                    "obs": obs,
                    "grid_row": r,
                    "grid_col": c,
                }
            )
        )
    panel = pd.concat(parts, ignore_index=True)

    # Verify grid-cell grouped folds never split co-located stations across train/test
    for tr, te in folds(
        panel, "space", n_splits=3, group_col=("grid_row", "grid_col"), seed=42
    ):
        tr_cells = set(
            panel.loc[tr, ["grid_row", "grid_col"]].itertuples(index=False, name=None)
        )
        te_cells = set(
            panel.loc[te, ["grid_row", "grid_col"]].itertuples(index=False, name=None)
        )
        assert tr_cells.isdisjoint(te_cells)

    # In-memory fit_experiment with interactions + normalized conformal + in-memory predict
    exp = ac.fit_experiment(
        panel,
        model="huber",
        time_encoding="UTC",
        interactions=True,
        weekend=True,
        calibration="normalized",
    )
    overall = exp.metrics[exp.metrics.group == "overall"].set_index("method")
    assert overall.loc["corrected", "rmse"] < overall.loc["raw", "rmse"]
    assert "winkler" in exp.metrics.columns
    fresh_pred = exp.predict(panel[["station_id", "time", "sim"]].head(10))
    assert {"corrected", "predicted_residual", "lower", "upper"} <= set(fresh_pred)

    saved = exp.save(tmp_path / "exp_out")
    assert (saved / "model.joblib").is_file()

    # In-memory compare_frame with custom estimator, interactions, and grid_col CV
    cmp_res = ac.compare_frame(
        panel,
        models=["mean_bias", "linear", "huber"],
        estimators={"custom_ridge": Ridge(alpha=2.0)},
        strategy="joint",
        n_splits=3,
        gap_hours=6,
        group_col=("grid_row", "grid_col"),
        interactions=True,
    )
    board = cmp_res.leaderboard.set_index("model")
    assert {
        "rmse_gain",
        "mae_gain",
        "sites_improved",
        "sites_improved_pct",
        "fold_rmse_std",
    } <= set(board.columns)
    assert board.loc["huber", "sites_improved_pct"] == 100.0
    assert board.loc["custom_ridge", "rmse_gain"] > 0

    # Moving-block paired bootstrap CI
    boot = ac.paired_bootstrap(
        cmp_res.predictions["obs"],
        cmp_res.predictions["raw"],
        cmp_res.predictions["huber"],
        block_size=24,
        n_boot=300,
    )
    assert boot["rmse_gain_low"] > 0 and boot["mae_gain_low"] > 0


def test_predict_cli_inherits_defaults_and_column_override(tmp_path, monkeypatch):
    t = pd.date_range("2024-01-01", periods=60, freq="h")
    train_sim = tmp_path / "train_sim.csv"
    train_obs = tmp_path / "train_obs.csv"
    pd.DataFrame({"SITE": "007", " stamp ": t, "PM25": 20.0}).rename(
        columns={" stamp ": "stamp"}
    ).to_csv(train_sim, index=False)
    pd.DataFrame({"station_id": "007", "time": t, "obs": 26.0}).to_csv(
        train_obs, index=False
    )

    cfg = tmp_path / "cfg.yaml"
    cfg.write_text(
        yaml.safe_dump(
            {
                "simulation": {
                    "path": "train_sim.csv",
                    "timezone": "UTC",
                    "columns": {"SITE": "station_id", "stamp": "time", "PM25": "sim"},
                },
                "observation": {"path": "train_obs.csv", "timezone": "UTC"},
                "model": "mean_bias",
                "output": "bundle_dir",
            }
        )
    )
    ac.run(cfg)

    # 1) Inherit timezone, scale, and columns automatically without CLI flags!
    out1 = tmp_path / "pred_inherited.csv"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "atomcorrect",
            "predict",
            str(tmp_path / "bundle_dir/model.joblib"),
            str(train_sim),
            str(out1),
        ],
    )
    main()
    p1 = pd.read_csv(out1, dtype={"station_id": str})
    assert (p1.station_id == "007").all() and np.allclose(p1.corrected, 26.0)

    # 2) Override column mapping via --column on differently named CSV
    alt_sim = tmp_path / "alt_sim.csv"
    pd.DataFrame({"id": "007", "ts": t, "val": 30.0}).to_csv(alt_sim, index=False)
    out2 = tmp_path / "pred_mapped.csv"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "atomcorrect",
            "predict",
            str(tmp_path / "bundle_dir/model.joblib"),
            str(alt_sim),
            str(out2),
            "--column",
            "id=station_id",
            "--column",
            "ts=time",
            "--column",
            "val=sim",
        ],
    )
    main()
    p2 = pd.read_csv(out2, dtype={"station_id": str})
    assert np.allclose(p2.corrected, 36.0)

    # 3) CLI compare & cv subcommands
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "atomcorrect",
            "compare",
            str(cfg),
            "--models",
            "mean_bias",
            "huber",
            "--output",
            str(tmp_path / "cmp_cli"),
        ],
    )
    main()
    assert (tmp_path / "cmp_cli/leaderboard.csv").is_file()

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "atomcorrect",
            "demo",
            "--output",
            str(tmp_path / "cli_demo"),
        ],
    )
    main()
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "atomcorrect",
            "cv",
            str(tmp_path / "cli_demo/config.yaml"),
            "--strategy",
            "joint",
            "--folds",
            "2",
            "--models",
            "linear",
            "median",
            "--output",
            str(tmp_path / "cv_cli"),
        ],
    )
    main()
    assert (tmp_path / "cv_cli/fold_metrics.csv").is_file()

