# Changelog

## 0.5.0 — 2026-12-20

- Launch the local Chinese station interface with `atomcorrect-desktop` or the Windows source launcher.
- Run synthetic or paired CSV experiments with four correction models, inspect held-out metrics and plots, and download results including the input files.

## 0.4.2 — 2026-12-18

- Preserve longitude for solar station input and prediction. Fix PyPI documentation links and expand the Python API guide.

## 0.4.1 — 2026-12-18

- Use absolute GitHub raw URLs for the README banner and figures on PyPI. No changes to model behavior or public APIs.

## 0.4.0 — 2026-12-18

- Resample aligned hourly station panels with bounded batches using paired_bootstrap(timestamps=...). Solar weekend flags now follow local mean solar dates.

- Added DataFrame-first Python APIs (`fit_experiment`, `compare_frame`, `predict_frame`) alongside YAML/CLI workflows, plus optional Parquet station input.
- Vectorized timezone normalization in `io.timestamps` and `BallTree` Haversine nearest-grid extraction in `cmaq_grid` with multi-file/glob concentration inputs and MCIP `met_path` meteorological covariates.
- Added local/solar diurnal phase encoding, `sim × hour` multiplicative interactions, weekend indicators, and robust/L1 regressors (`ridge`, `huber`, `median`, `hist_gbm`).
- Added heteroscedastic `NormalizedConformal` and `ConformalizedQuantile` (CQR) interval calibrators, `winkler_score`, and moving-block `paired_bootstrap` confidence intervals.
- Enhanced `compare` and `cv` with `mae_gain`, `sites_improved_pct`, `fold_rmse_std`, custom `estimators`, and `group_col` grid-cell/cluster spatial holdouts.
- Unified single-source package version metadata, added `py.typed` (PEP 561), inherited training defaults and `--column` mapping in `atomcorrect predict`, ensured headless-safe Matplotlib rendering on Windows, and expanded CI across Linux and Windows.
- Added an offline demo, shared-pair model rankings, comparison plot, and reproducible California repeated-validation example.

## 0.2.0 — 2026-12-17

- Added an offline California EPA EQUATES benchmark with 146,032 paired station-hours, grid-aware holdouts and paired daily resampling.
- Added air quality diagnostics, observed pollution episodes and the report CLI with PDF, self-contained HTML, XLSX and vector plots.
- Added atomcorrect.plotting with 12 composable plots and numerical helpers for model skill, lag correlations and wind sectors.

- Added station and joint holdouts, episode and seasonal diagnostics, coverage gaps, estimator injection and simulation-only prediction.
- Validated IOAPI dates, grid bounds and local hour counts. Avoid changing the Matplotlib backend at import.
- Added the synthetic benchmark, vector artwork, bilingual guide, notebook and documentation checks.

## 0.1.0

- Station CSV alignment with explicit source timezones and quality-control audit.
- Initial CMAQ IOAPI nearest-grid extraction with GRIDCRO2D and TFLAG.
- Mean bias, linear regression, random forest and optional XGBoost residual correction.
- Chronological train/calibration/test separation and split conformal intervals.
- Paired metrics, station and daily pollution evaluation, plots and static HTML report.
- Synthetic demonstration, configuration templates and automated tests.
