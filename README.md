[![AtomCorrect — Atmospheric Model Correction Toolkit](docs/assets/breeze.gif)](docs/assets/logo.png)

[![PyPI](https://img.shields.io/pypi/v/atomcorrect?style=flat-square&labelColor=336584&color=137d79)](https://pypi.org/project/atomcorrect/)
[![Python](https://img.shields.io/badge/python-3.10%2B-137d79?style=flat-square&labelColor=336584&color=137d79)](pyproject.toml)
[![Tests](https://img.shields.io/github/actions/workflow/status/maohuayu/AtomCorrect/ci.yml?style=flat-square&labelColor=336584&color=137d79)](https://github.com/maohuayu/AtomCorrect/actions/workflows/ci.yml)
[![Coverage](https://img.shields.io/badge/coverage%20%400dec4bf-93%25-168575?style=flat-square&labelColor=336584&color=137d79)](https://github.com/maohuayu/AtomCorrect/actions/runs/50039509944/job/154257706685)
[![Downloads](https://img.shields.io/pypi/dm/atomcorrect?style=flat-square&labelColor=336584&color=137d79)](https://pypistats.org/packages/atomcorrect)
[![MIT](https://img.shields.io/github/license/maohuayu/AtomCorrect?style=flat-square&labelColor=336584&color=137d79)](LICENSE)

[简体中文](README.zh-CN.md) · [Quickstart](docs/quickstart.md) · [Notebook](examples/tutorial.ipynb) · [API](docs/api.md) · [Gallery](docs/tutorials.md) · [Plotting](docs/plotting.md)

# AtomCorrect · v0.3.0 in development

Match atmospheric simulations to station observations, learn the residual and evaluate corrected concentrations on held-out hours or sites. One YAML file records how the experiment was run.

![Synthetic hourly PM₂.₅ correction](docs/assets/daylight.gif)

Synthetic example · Site 001, 25–27 January. Orange shows linear correction. [Compare four methods](docs/assets/overview.png)

<picture>
  <img width="100%" alt="Alignment, holdouts, correction, calibration, plots and reports" src="docs/assets/features-en-light.svg">
</picture>

A timezone mismatch can look like a model error. Dropping missing rows separately can make two models appear to have different skill. AtomCorrect records unmatched keys, preserves station IDs and compares raw and corrected predictions on identical pairs.

## Choose a command by research question

| Question | Command | Where to look |
|---|---|---|
| Did the observations match the simulation? | `run` | Unmatched keys and valid pairs in `alignment_audit.json` |
| Which method has the lowest error on the same hours? | `compare` | `leaderboard.csv` and `comparison.png` |
| Does the correction transfer to another period or station? | `cv` | `fold_metrics.csv` and `fold_audit.csv` |
| Which episodes have the largest peak timing errors? | `report` | [Example EPA diagnostic report](docs/assets/EQUATES_spatial_report.pdf) |
| Can I correct simulations without new observations? | `predict` | A prediction CSV from a fitted model |

**Reading the leaderboard**  
By default, `compare` scores raw simulation, mean bias correction, linear regression and random forest. Learners share the same training rows and all methods share the same test pairs. The raw baseline stays in every ranking. A positive `rmse_gain` means RMSE fell relative to raw. Check MAE and signed bias as well, and reserve independent data for a final assessment after model selection.

## Run the example

Install this checkout with Python 3.10+. The published [v0.2.0](https://github.com/maohuayu/AtomCorrect/releases/tag/v0.2.0) predates these commands.

```bash
python -m pip install -e .
atomcorrect demo --output demo
atomcorrect compare demo/config.yaml --models linear mean_bias --output ranking
atomcorrect cv demo/config.yaml --strategy joint --folds 3 --gap-hours 24 --output joint
```

Open `demo/results/report.html` or inspect `leaderboard.csv` and `comparison.png` in `demo/comparison/`. Use a fresh output directory each time. [Cross-validation and buffer rules](docs/quickstart.md#cross-validation)

### Train and reuse a model

```bash
python examples/generate_demo.py
atomcorrect run examples/config.yaml
```

Open `examples/results/report.html`. Use a fresh output path to rerun. The generator replaces its two demo CSVs. To score new simulation rows with your own trusted bundle, keep the training units and features.

```bash
atomcorrect predict examples/results/model.joblib examples/simulation.csv predictions.csv --timezone UTC
```

## Bring your own station data

Suppose the model timestamps use UTC and monitors record local time in China. These two rows describe the same station-hour. Values are rounded from the synthetic demo. Supply a full series spanning training, calibration and testing for an actual run.

**`simulation.csv`**

```csv
station_id,time,sim,temperature
001,2023-01-01 00:00:00,33.22,15.0
```

**`observations.csv`**

```csv
station_id,time,obs
001,2023-01-01 08:00:00,44.85
```

The training residual is **44.85 − 33.22 = +11.63 µg/m³**, indicating underprediction. At inference, AtomCorrect adds the estimated residual to the simulation and clips negative concentrations to zero. Reported mean bias uses the opposite sign convention, prediction minus observation.

Save `station.yaml` beside both files. Omit the features line if temperature is unavailable. To try this configuration with a complete dataset, save it inside the generated `demo/` directory.

```yaml
simulation: {path: simulation.csv, timezone: UTC}
observation: {path: observations.csv, timezone: Asia/Shanghai}
features: [temperature]
model: linear
split: {train_fraction: 0.6, calibration_fraction: 0.2}
unit: ug/m3
output: station_results
```

```bash
atomcorrect run station.yaml
```

Run from the configuration directory. Check `station_results/alignment_audit.json` before opening `station_results/report.html`. If pair counts are unexpectedly low, check time zones, leading zeros in station IDs and duplicate keys.

## Diagnostic reports

Reuse a completed experiment without retraining. Compare site errors, daily detection, peak timing and interval coverage in HTML, PDF, Excel, CSV, SVG and PNG.

[Methods and examples](docs/diagnostics.md) · [EPA spatial report](docs/assets/EQUATES_spatial_report.pdf)

```bash
atomcorrect report examples/results --output review
```

## Real-data benchmark · EPA EQUATES

Across 146,032 paired station-hours at 76 California sites in Q1 2019, linear correction reduced spatial holdout RMSE from 7.67 to 7.40 µg/m³ but increased temporal holdout RMSE from 4.88 to 5.32 µg/m³. Each protocol has a different test set.

[Design and results](docs/equates.md) · [Data and reproduction](examples/equates/README.md)

![California CMAQ and AQS benchmark](docs/assets/equates.png)

```bash
python examples/equates/benchmark.py --output examples/results_equates
```

## Does correction transfer across sites and time?

This second experiment uses the same California dataset with repeated holdouts. Rolling validation expands training forward with a 24-hour gap before testing. Spatial validation holds out one of three station groups and removes training sites within 10 km of a test site. Joint validation crosses three station groups with three time windows and excludes the entire history of each held-out site.

| Protocol | Folds | Test pairs | RMSE raw → linear | MAE raw → linear |
|---|---:|---:|---:|---:|
| Rolling | 3 | 110,277 | 5.95 → 5.75 | 3.52 → 3.78 |
| Spatial | 3 | 146,032 | 6.58 → 6.26 | 3.80 → 3.73 |
| Joint | 9 | 110,277 | 5.95 → 5.78 | 3.52 → 3.80 |

Errors are in µg/m³, pooled over held-out pairs. Spatial testing includes earlier dates. Compare methods within each row.

![Change in RMSE and MAE across nine joint California holdouts](docs/assets/joint-errors.png)

Each cell shows **linear error minus raw error**. Teal indicates improvement and orange indicates higher error. RMSE fell for all three site groups in the first window and rose for all three in the second. Despite lower pooled RMSE, MAE rose in eight of nine folds. The ranking alone hides this trade-off.

Reproduce the table from the repository root. The heatmap uses `epa_cv/joint/fold_metrics.csv`.

```bash
python examples/equates/cross_validation.py --output epa_cv
```

## Synthetic PM₂.₅ experiment

Four fictional stations, 30 days, seed 42. The chronological 60/20/20 split leaves 563 paired station-hours for testing. The generator adds a linear bias plus noise, favouring linear regression. These results do not estimate real CMAQ performance.

| Method | RMSE (µg/m³) | MAE (µg/m³) | MB (µg/m³) |
|---|---:|---:|---:|
| Raw | 20.96 | 18.23 | −17.83 |
| Mean bias | 11.02 | 8.99 | 0.24 |
| Linear | 7.33 | 5.74 | 0.11 |
| Random forest | 7.58 | 5.91 | 0.07 |

The linear model’s nominal 90% interval covered 497/563 observations (88.28%), with a mean width of 22.43 µg/m³. Dependence and distribution shift can reduce coverage.

Rebuild the overview and eight figures with `python examples/benchmark.py`. See the [generator](examples/generate_demo.py), [configuration](examples/config.yaml), [scores](docs/assets/benchmark.csv) and [episode analysis](docs/tutorials.md).

## Atmospheric plotting

[Explore 12 plots and export examples](docs/plotting.md), including Taylor and target diagrams, hourly bias, residual autocorrelation and wind sectors. The annual example uses fictional sites and independent synthetic fields.

| Synthetic diagnostics | Synthetic comparisons |
|:---:|:---:|
| [![Hourly series](docs/assets/series.png)](docs/assets/series.png)<br>Hourly series | [![Observed vs predicted](docs/assets/density.png)](docs/assets/density.png)<br>Observed vs predicted |
| [![Interval calibration](docs/assets/calibration.png)](docs/assets/calibration.png)<br>Interval calibration | [![Model skill](docs/assets/skill.png)](docs/assets/skill.png)<br>Model skill |
| [![Temporal patterns](docs/assets/cycles.png)](docs/assets/cycles.png)<br>Temporal patterns | [![Spatial fields](docs/assets/field.png)](docs/assets/field.png)<br>Spatial fields |


## From separate scripts to one experiment

| Manual step | Recorded by AtomCorrect |
|---|---|
| Reconcile clocks and sites | UTC alignment, duplicate checks and unmatched counts |
| Rebuild masks for each learner | Shared time, space or joint partitions with excluded rows |
| Recompute errors and plots | Paired site, season, concentration and episode scores |
| Recover a past run | Input hashes, dependencies, YAML, fitted model and calibrator |

<picture>
  <img width="100%" alt="Pair records, split data, fit residuals and evaluate" src="docs/assets/workflow-en-light.svg">
</picture>

- **Inputs** — station CSVs with station_id, time and sim or obs. Optional [CMAQ IOAPI](examples/config_ioapi.yaml) nearest-cell extraction requires the netcdf extra.
- **Models** — mean_bias, linear, random_forest, optional xgboost and cloneable scikit-learn regressors. Fit observation minus simulation, then add the predicted residual and floor at zero.
- **Evaluation** — RMSE, MAE, MB (prediction minus observation), NMB, Pearson r, R², interval coverage, width and coverage gap. See the [workflow and assumptions](docs/guide.md).
- **Limits** — retrospective episode labels use observed daily means. Check forecast-time feature availability, units and grid identity. Single holdouts cannot establish causal mechanisms or guarantee subgroup coverage.

## Contribute and cite

Next priorities are multi-season validation, repeated spatial folds and calibration under dependence. Cite AtomCorrect contributors, the version or commit, and this repository.

[Roadmap](ROADMAP.md) · [Contributing](CONTRIBUTING.md) · [Citation](docs/citation.md) · [CITATION.cff](CITATION.cff) · [Changes](CHANGELOG.md) · [Security](SECURITY.md)
