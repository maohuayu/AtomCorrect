# AtomCorrect

**Atmospheric Model Correction Toolkit** · v0.1.0

An open-source Python toolkit for reproducible station-level bias correction, evaluation and uncertainty calibration of atmospheric model outputs. Initial focus: hourly CMAQ PM2.5.

[中文说明](README.zh-CN.md)

## Why AtomCorrect?

Atmospheric researchers frequently need to write separate scripts to match simulation and observations, estimate systematic errors, train correction models and evaluate uncertainty. AtomCorrect provides a configurable workflow with auditable inputs, chronological partitions and comparable outputs.

```mermaid
flowchart LR
    A[CMAQ outputs] --> C[Station-time alignment]
    B[Observations] --> C
    C --> D[Train residual model]
    D --> E[Independent calibration]
    E --> F[Independent test evaluation]
    F --> G[Predictions, metrics, figures and report]
```

## Quick start

Python 3.10 or newer. From the repository root:

```bash
python -m pip install -e .
python examples/generate_demo.py
atomcorrect run examples/config.yaml
```

Open `examples/results/report.html`. The demo data are entirely synthetic, with deliberately introduced model bias; they are not scientific evidence of performance on real CMAQ output. Use a new output directory for every run (the tool refuses to overwrite existing results).

Optional extras:

```bash
python -m pip install -e '.[netcdf,xgboost]'
```

Use `model: xgboost` for XGBoost; other available models are `mean_bias`, `linear`, and `random_forest`. Models learn observed minus simulated concentration, then add the estimated residual to the simulation and clip the resulting concentration to zero. The reported predicted residual is the effective adjustment after clipping. Additional numeric predictors may be supplied in the simulation CSV; they must be available at prediction time and must not encode observations from the held-out period.

## Inputs

Station-level CSV files (header required):

```csv
station_id,time,sim,temperature
001,2023-01-01 00:00:00,34.5,12.8
```

```csv
station_id,time,obs
001,2023-01-01 08:00:00,41.2
```

Every file declares its source timezone in YAML. Naive timestamps are localized and all timestamps are converted to UTC before exact station/time matching. Offset-aware timestamps retain their explicit offset. The examples above refer to the same instant if the simulation is UTC and observations use Asia/Shanghai. If timestamps denote different averaging windows (start/end hour), align their semantics before running. Duplicates are rejected, negative/nonfinite concentrations are treated as missing, and missing observations are excluded from fitting and metrics, not interpolated. Rename source columns using `columns: {StationCode: station_id, DateTime: time, PM25: sim}`. Supply an explicit positive `scale` for unit conversion; the tool does not infer units.

### CMAQ IOAPI NetCDF

Use `examples/config_ioapi.yaml` with a matching MCIP `GRIDCRO2D` containing `LAT` and `LON`, a station CSV with `station_id,lat,lon`, and a CMAQ file containing a selected concentration variable on `TSTEP,LAY,ROW,COL` (LAY optional) and `TFLAG` (YYYYDDD, HHMMSS). Extraction selects the nearest grid center using great-circle distance, with an optional maximum distance in km. Grid dimensions and shared projection attributes are checked; the user must verify matching grids, variable semantics and units. The toolkit does not calculate aerosol species sums, convert gas mixing ratios, or implement bilinear interpolation. One CMAQ file per run; concatenate compatible files beforehand or use station CSVs. IOAPI is tested on synthetic fixtures only.

## Evaluation design

All stations share the same chronological split (default 60% train / 20% calibration / 20% test by distinct timestamps). Imputation and model fitting occur exclusively on the training block. Calibration uses the separate calibration block; the test block is untouched until final evaluation. Model choice and hyperparameters must be specified before inspecting the test data. No hyperparameter tuning is performed. Rows without observations can receive predictions in the test block.

Intervals use absolute calibration errors and the finite-sample split conformal rank `ceil((n+1)*coverage)`. Insufficient calibration samples are rejected. Ordinary split conformal coverage guarantees require exchangeability, which is generally questionable for serially and spatially dependent atmospheric data. Treat target coverage as nominal and inspect empirical test coverage and mean interval width. This release does not implement block conformal or formal conditional coverage guarantees.

Metrics: RMSE, MAE, MB (predicted minus observed), NMB (%), Pearson R, R², empirical interval coverage (PICP) and mean interval width (MPIW). Raw and corrected estimates are compared on identical valid pairs. Daily high-pollution evaluation uses station-local observed daily averages from test records and a configurable valid-hour count; default threshold 75 µg/m³ is a demo convention, not a regulatory compliance claim. Partial boundary days may be included if they meet the configured minimum valid hours.

## Outputs

| File | Contents |
| --- | --- |
| `aligned_data.csv`, `alignment_audit.json` | Matching and quality-control audit |
| `split_audit.csv` | Partition dates and counts |
| `test_predictions.csv` | Raw, observed, corrected, residual and interval bounds |
| `metrics.csv`, `daily_pollution.csv` | Overall, station and daily pollution diagnostics |
| `scatter.png`, `timeseries.png`, `report.html` | Evaluation figures and static report |
| `model.joblib` | Fitted model/calibrator and feature metadata (load trusted files only) |
| `run_metadata.json`, `config.yaml` | Input hashes, versions, parameters and configuration |

Python API: `from atomcorrect import run; run('examples/config.yaml')`. `atomcorrect.metrics` and `SplitConformal` can also be called independently.

## Status and roadmap

This is an initial research-software release, not operational forecasting software. Supported: CSV, initial IOAPI extraction, chronological holdout, baseline residual regressors, split conformal calibration and static reports. Planned: strict leave-station and spatiotemporal validation, block-aware calibration, additional model formats, state-aware TCN/GNN/MoE, explainability and a prediction-only CLI for applying saved models to new data. Unpublished methods and private observational datasets are not included.

## Development

```bash
python -m pip install -e '.[dev,netcdf,xgboost]'
pytest -q
```

Bug reports and contributions are welcome. Include a minimal synthetic reproducer, version, data schema and expected behavior. Do not upload restricted observations or model datasets.

License: MIT. See `CITATION.cff` for citation metadata. No PyPI or DOI publication is claimed.
