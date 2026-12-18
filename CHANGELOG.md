# Changelog

## 0.3.0 — Unreleased

- Added an offline demo, shared-pair model rankings and a comparison plot.
- Added expanding temporal, buffered spatial and crossed joint validation with per-fold audits.
- Added a reproducible California repeated-validation example.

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
