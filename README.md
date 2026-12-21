[![AtomCorrect — Atmospheric Model Correction Toolkit](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/atmosphere.svg)](#desktop)

[![PyPI](https://img.shields.io/pypi/v/atomcorrect?style=flat-square&labelColor=26283F&color=6747EC)](https://pypi.org/project/atomcorrect/)
[![Python](https://img.shields.io/badge/python-3.10%2B-6747EC?style=flat-square&labelColor=26283F&color=6747EC)](https://github.com/maohuayu/AtomCorrect/blob/main/pyproject.toml)
[![Tests](https://img.shields.io/github/actions/workflow/status/maohuayu/AtomCorrect/ci.yml?style=flat-square&label=tests&labelColor=26283F)](https://github.com/maohuayu/AtomCorrect/actions/workflows/ci.yml)
[![Documentation](https://img.shields.io/github/actions/workflow/status/maohuayu/AtomCorrect/docs.yml?style=flat-square&label=docs&labelColor=26283F)](https://github.com/maohuayu/AtomCorrect/actions/workflows/docs.yml)
[![Downloads](https://img.shields.io/pypi/dm/atomcorrect?style=flat-square&labelColor=26283F&color=6747EC)](https://pypistats.org/packages/atomcorrect)
[![MIT](https://img.shields.io/github/license/maohuayu/AtomCorrect?style=flat-square&labelColor=26283F&color=6747EC)](https://github.com/maohuayu/AtomCorrect/blob/main/LICENSE)

[简体中文](https://github.com/maohuayu/AtomCorrect/blob/main/README.zh-CN.md) · [Quickstart](https://github.com/maohuayu/AtomCorrect/blob/main/docs/quickstart.md) · [Notebook](https://github.com/maohuayu/AtomCorrect/blob/main/examples/tutorial.ipynb) · [API](https://github.com/maohuayu/AtomCorrect/blob/main/docs/api.md) · [Gallery](https://github.com/maohuayu/AtomCorrect/blob/main/docs/tutorials.md) · [Plotting](https://github.com/maohuayu/AtomCorrect/blob/main/docs/plotting.md)

# AtomCorrect

**[Download the latest desktop source](https://github.com/maohuayu/AtomCorrect/archive/refs/heads/main.zip)** · [PyPI v0.5.0](https://pypi.org/project/atomcorrect/0.5.0/) · [Changelog](https://github.com/maohuayu/AtomCorrect/blob/main/CHANGELOG.md)

[Desktop](#desktop) · [Quick start](#quick-demo) · [Models](#model-guide) · [Station data](#station-data) · [CMAQ grids](#grid-data) · [Report tour](#read-report) · [Validation](#cv-guide) · [Site analysis](#site-results) · [Intervals](#interval-guide) · [Outputs](#output-guide)

Match atmospheric simulations to station observations, learn the residual and evaluate corrected concentrations on held-out hours or sites. One YAML file records how the experiment was run.

![Synthetic hourly PM₂.₅ correction](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/hourly.svg)

Synthetic example · Site 001, 25–27 January. Violet shows linear correction, teal shows observations and orange shows the raw simulation. The observation gap at 10:00 UTC on 27 January is intentional in the synthetic data. [Compare four methods](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/overview.png)

<picture>
  <img width="100%" alt="Alignment, holdouts, correction, calibration, plots and reports" src="https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/features-en.svg">
</picture>

A timezone mismatch can look like a model error. Dropping missing rows separately can make two models appear to have different skill. AtomCorrect records unmatched keys, preserves station IDs and compares raw and corrected predictions on identical pairs.

<a id="desktop"></a>

## AtomCorrect Desktop · Chinese interface

[![Desktop showing CSV predictor selection, random forest settings and test results](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/desktop-interactive.png)](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/desktop-interactive.png)

*Current source build · Synthetic station CSVs · 150-tree random forest using temperature, wind speed and pressure as additional predictors. Click to enlarge.*

Select a station and hover over the timeline for UTC readings. The chart previews up to 200 stations and the latest 720 records per station. Scores cover the full test set. Badges show relative changes in RMSE, MAE and absolute bias, and the signed difference in Pearson r. Downloads retain all test records.

For the interface shown above, install the main branch in a fresh Python 3.10+ environment. PyPI v0.5.0 predates the tuning panel and interactive charts. Save the results before stopping the server with Ctrl+C.

```bash
python -m pip install "https://github.com/maohuayu/AtomCorrect/archive/refs/heads/main.zip"
atomcorrect-desktop
```

[Download the source ZIP](https://github.com/maohuayu/AtomCorrect/archive/refs/heads/main.zip), extract it and double-click `Start-AtomCorrect.cmd` on Windows. Python 3.10+ and internet access are required for initial setup. Select **运行订正** to run the synthetic example locally or import two station CSVs.

Under **导入站点 CSV**, select extra numeric predictors from the simulation table (e.g. precipitation, wind speed or pressure). Custom headers, including Chinese names, are supported. Leave all boxes unchecked for the default simulation and hourly features. Only select variables available at prediction time. Mean bias correction ignores extra predictors. The results ZIP records the selection in `config.yaml`.

### Tune a model in the desktop interface

Choose **订正模型** to display its settings. Switching models or clicking **恢复默认值** resets the controls. For example, choose **极端随机树**, set **树的数量** to 300 and run. The results show the settings and the ZIP includes `model_params` in `config.yaml`. Use a separate validation period for tuning and reserve the final test period for evaluation.

| Family | Model keys | Example controls |
|---|---|---|
| Linear and robust | `linear`, `ridge`, `elastic_net`, `huber`, `median` | Intercept, regularization or quantile |
| Trees | `decision_tree`, `random_forest`, `extra_trees` | Depth or tree count, minimum leaf size |
| Boosting | `gradient_boosting`, `hist_gbm`, `xgboost` | Learning rate, depth and iterations |
| Kernel | `svr` | C and epsilon |
| Neural network | `mlp` | Hidden units, initial learning rate and iterations |
| Baseline | `mean_bias` | No tuning |

XGBoost requires an optional installation. For the Windows launcher, run `.desktop-env\Scripts\python.exe -m pip install xgboost` in the project folder after first launch, then restart. SVR and quantile regression can be slow on large datasets.

## Choose a command by research question

| Question | Command | Where to look |
|---|---|---|
| Did the observations match the simulation? | `run` | Unmatched keys and valid pairs in `alignment_audit.json` |
| Which method has the lowest error on the same hours? | `compare` | `leaderboard.csv` and `comparison.png` |
| Does the correction transfer to another period or station? | `cv` | `fold_metrics.csv` and `fold_audit.csv` |
| Which episodes have the largest peak timing errors? | `report` | [Example EPA diagnostic report](https://github.com/maohuayu/AtomCorrect/blob/main/docs/assets/EQUATES_spatial_report.pdf) |
| Can I correct simulations without new observations? | `predict` | A prediction CSV from a fitted model |

**Reading the leaderboard**  
By default, `compare` scores raw simulation, mean bias correction, linear regression and random forest. Learners share the same training rows and all methods share the same test pairs. The raw baseline stays in every ranking. A positive `rmse_gain` means RMSE fell relative to raw. Check MAE and signed bias as well, and reserve independent data for a final assessment after model selection.

<a id="quick-demo"></a>

## Run the example

This CLI example uses the PyPI release. Skip the first line if you already installed the source build.

```bash
python -m pip install atomcorrect==0.5.0
atomcorrect demo --output demo
atomcorrect compare demo/config.yaml --models linear mean_bias --output ranking
atomcorrect cv demo/config.yaml --strategy joint --folds 3 --gap-hours 24 --output joint
```

Open `demo/results/report.html`, `demo/comparison/leaderboard.csv`, or `ranking/leaderboard.csv` and `comparison.png`. Use a fresh output directory each time. [Cross-validation and buffer rules](https://github.com/maohuayu/AtomCorrect/blob/main/docs/quickstart.md#cross-validation)

<a id="model-guide"></a>

### What happens to missing hours?

The offline demo simulates four stations for 30 days. The model provides 2,880 hourly values, while the observation file has 2,815 records. AtomCorrect keeps the 65 simulation-only rows on the timeline. A row can receive a prediction without contributing to the error statistics.

| UTC block | Purpose | Simulated hours across sites | Valid pairs | Unpaired |
|---|---|---:|---:|---:|
| Jan 1–18 | Fit residuals | 1,728 | 1,697 | 31 |
| Jan 19–24 | Calibrate intervals | 576 | 555 | 21 |
| Jan 25–30 | Evaluate predictions | 576 | 563 | 13 |

To verify these counts, compare `demo/results/alignment_audit.json` with `split_audit.csv`. The test prediction file has 576 rows. All four scores below use the 563 rows with observations.

### Compare models on the same hours

![RMSE for four methods in the synthetic demo](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/comparison.svg)

The mean correction removes a constant offset. Linear regression can also change the size of the correction with simulated concentration, temperature and time of day. The synthetic generator includes a linear relationship, so a small advantage over random forest here says little about a different emissions inventory or season.

| Method | What it tests | What to inspect |
|---|---|---|
| Raw | The unmodified simulation | Bias direction and peak timing |
| Mean bias | Whether a constant offset suffices | Remaining error at high concentrations |
| Linear | Whether the required adjustment changes with inputs | Extrapolation beyond the training range |
| Random forest | Whether nonlinear interactions improve predictions | Held-out sites and rare pollution episodes |
| XGBoost (optional) | Whether boosted trees improve on the other baselines | Gains across folds under the same budget |

To include XGBoost, install the extra from the repository root and supply the complete learner list. Raw simulation is included automatically.

```bash
python -m pip install -e ".[xgboost]"
atomcorrect compare demo/config.yaml --models mean_bias linear random_forest xgboost --output extended
```

### Train and reuse a model

```bash
python examples/generate_demo.py
atomcorrect run examples/config.yaml
```

Open `examples/results/report.html`. Use a fresh output path to rerun. The generator replaces its two demo CSVs. To score new simulation rows with your own trusted bundle, keep the training units and features.

```bash
atomcorrect predict examples/results/model.joblib examples/simulation.csv predictions.csv --timezone UTC
```

<a id="station-data"></a>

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

<a id="grid-data"></a>

### Working directly with CMAQ output

For gridded simulations, the [IOAPI template](https://github.com/maohuayu/AtomCorrect/blob/main/examples/config_ioapi.yaml) uses three files to convert a model field into station series. The observation CSV still supplies the reference concentrations.

| Input | Required information | Check before fitting |
|---|---|---|
| CMAQ concentration file | Target variable, layer and TFLAG | Confirm the variable represents the intended mass concentration and units |
| MCIP GRIDCRO2D | LAT and LON | Use the same domain and grid as the concentration file |
| Station CSV | station_id, lat, lon | Keep IDs as strings and coordinates in decimal degrees |

The template uses layer 0 and a maximum station-to-cell distance of 10 km. Replace the placeholder variable and file paths with your own. A distance violation stops extraction. Inspect the coordinates and domain before increasing the limit.

```bash
python -m pip install -e ".[netcdf]"
atomcorrect run examples/config_ioapi.yaml
```

Supply your own grids and observations. Relative paths start at the YAML directory. For additional predictors such as temperature and humidity, prepare station CSVs first.

## Diagnostic reports

Reuse a completed experiment without retraining. Compare site errors, daily detection, peak timing and interval coverage in HTML, PDF, Excel, CSV, SVG and PNG.

[Methods and examples](https://github.com/maohuayu/AtomCorrect/blob/main/docs/diagnostics.md) · [EPA spatial report](https://github.com/maohuayu/AtomCorrect/blob/main/docs/assets/EQUATES_spatial_report.pdf)

```bash
atomcorrect report examples/results --output review
```

To reproduce the synthetic pages below, run `atomcorrect report demo/results --output demo_review`.

<a id="read-report"></a>

### Reading the diagnostic report

These four pages come from the synthetic demo. Select a preview to inspect the full panel. The EPA report linked above uses a separate real-world dataset.

| Overall performance | Interval coverage |
|:---:|:---:|
| [![Paired scores and residual autocorrelation](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/report-overview.png)](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/report-overview.png) | [![Bias and coverage across observed concentration bins](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/report-coverage.png)](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/report-coverage.png) |
| **Episode detection** | **Peak timing and event phases** |
| [![Daily event detection and hourly peaks](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/report-episodes.png)](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/report-episodes.png) | [![Peak timing and errors before and after the peak](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/report-phases.png)](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/report-phases.png) |

### A lower peak error can leave the timing unchanged

The synthetic report selects days with at least 20 paired hours and an observed daily mean of at least 75 µg/m³. These are demonstration settings. Consecutive qualifying days at one station form an episode. The chart highlights station 004, where the highest observed peak occurred. The table below uses **station 001** to illustrate a timing error that survives correction.

| Jan 26–27, local time · 47 paired hours | Raw | Linear |
|---|---:|---:|
| Predicted peak (µg/m³) | 110.84 | 146.52 |
| Peak bias relative to 150.53 µg/m³ | −39.69 | −4.00 |
| Peak lag | +1 h | +1 h |
| Episode RMSE (µg/m³) | 26.93 | 6.86 |

Both predictions peak one hour after the observation. Peak bias compares the two maxima, even when they occur at different times. To inspect the error at the exact observed peak hour, use the peak row in `phases.csv`. For station 001 the raw error at that hour is −41.81 µg/m³.

## Real-data benchmark · EPA EQUATES

Across 146,032 paired station-hours at 76 California sites in Q1 2019, linear correction reduced spatial holdout RMSE from 7.67 to 7.40 µg/m³ but increased temporal holdout RMSE from 4.88 to 5.32 µg/m³. Each protocol has a different test set.

[Design and results](https://github.com/maohuayu/AtomCorrect/blob/main/docs/equates.md) · [Data and reproduction](https://github.com/maohuayu/AtomCorrect/blob/main/examples/equates/README.md)

![California CMAQ and AQS benchmark](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/equates.png)

```bash
python examples/equates/benchmark.py --output examples/results_equates
```

<a id="cv-guide"></a>

## How the validation folds work

![Training and testing cells for time, space and joint holdouts](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/cv-design.png)

Rows A–C represent station groups. Columns T0–T3 are successive time blocks. Each panel shows one fold before any optional gap or buffer. Green marks training data, orange marks test data and grey marks unused rows.

| Design | Question | What the model can see |
|---|---|---|
| Rolling time | Can the same network predict a later period? | Earlier hours at all stations |
| Spatial | Can a model transfer to held-out stations? | Other stations over the same dates |
| Joint | Can a model transfer to new sites in a later period? | Earlier hours at other sites only |

In the joint panel, group B is tested in T2. Training uses A and C in T0 and T1. Group B's earlier observations stay out, as do observations from A and C in T2. This separates two sources of information that may be available in a simpler holdout.

### Try all three designs on the demo

```bash
atomcorrect cv demo/config.yaml --strategy time --folds 3 --gap-hours 24 --models linear --output rolling_demo
atomcorrect cv demo/config.yaml --strategy space --folds 4 --models linear --output station_demo
atomcorrect cv demo/config.yaml --strategy joint --folds 3 --models linear --output joint_demo
```

With four demo sites, four spatial folds leave out one station at a time. This covers all 2,815 valid pairs. Rolling and joint validation reserve the initial time block for training, leaving 2,108 test pairs each. For joint validation, `--folds 3` produces nine folds from three site groups and three test windows.

**Choosing a gap or buffer**  
`--gap-hours 24` removes training records in the 24 hours immediately before testing. For spatial or joint validation, add `--stations sites.csv --buffer-km 10` to exclude training sites within 10 km of any test site. Supply station_id, lat and lon in your own CSV. The synthetic generator supplies no geographic coordinates. Choose a radius that reflects network density and the intended application.

Read site counts, UTC boundaries and paired counts in `fold_audit.csv` before interpreting `fold_metrics.csv`. A wider buffer leaves fewer training sites. The command fails if any fold lacks paired training or test data.

## Does correction transfer across sites and time?

This second experiment uses the same California dataset with repeated holdouts. Rolling validation expands training forward with a 24-hour gap before testing. Spatial validation holds out one of three station groups and removes training sites within 10 km of a test site. Joint validation crosses three station groups with three time windows and excludes the entire history of each held-out site.

| Protocol | Folds | Test pairs | RMSE raw → linear | MAE raw → linear |
|---|---:|---:|---:|---:|
| Rolling | 3 | 110,277 | 5.95 → 5.75 | 3.52 → 3.78 |
| Spatial | 3 | 146,032 | 6.58 → 6.26 | 3.80 → 3.73 |
| Joint | 9 | 110,277 | 5.95 → 5.78 | 3.52 → 3.80 |

Errors are in µg/m³, pooled over held-out pairs. Spatial testing includes earlier dates. Compare methods within each row.

![Change in RMSE and MAE across nine joint California holdouts](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/joint-errors.png)

Each cell shows **linear error minus raw error**. Teal indicates improvement and orange indicates higher error. RMSE fell for all three site groups in the first window and rose for all three in the second. Despite lower pooled RMSE, MAE rose in eight of nine folds. The ranking alone hides this trade-off.

Reproduce the table from the repository root. The heatmap uses `epa_cv/joint/fold_metrics.csv`.

```bash
python examples/equates/cross_validation.py --output epa_cv
```

<a id="site-results"></a>

### How many stations actually improved?

![Change in joint validation RMSE for 76 California stations](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/sites-ranked.png)

Each bar represents a site, ordered by linear RMSE minus raw RMSE. **36 stations improved and 40 worsened.** The largest improvement was 1.92 µg/m³ and the largest increase in error was 1.78 µg/m³.

Individual stations contributed between 730 and 1,608 paired hours. Pooled RMSE averages squared errors over all records before taking the square root. The chart gives each site one bar. The pooled score answers a network-wide error question, while the site count shows how broadly the gains were distributed.

### When does the direction of bias change?

![California mean diurnal cycle and hourly bias in local time](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/local-hours.png)

At 10 a.m. California time, the mean observed concentration was 6.37 µg/m³. Correction raised the raw mean from 4.64 to 6.32. At 4 a.m., the observed mean was 5.86 and correction raised 4.52 to 7.59, turning an underestimate into an overestimate.

The right panel shows median signed error by local hour. Shading spans the 25th to 75th percentiles. A difference between mean curves on the left need not equal a median error on the right. Run this code after the EPA cross-validation command to reproduce the figure.

```python
import pandas as pd
import matplotlib.pyplot as plt
from atomcorrect import plot

df = pd.read_csv("epa_cv/joint/predictions.csv", dtype={"station_id": str})
fig, axes = plt.subplots(1, 2, figsize=(12, 4), layout="constrained")
plot.diurnal_cycle(df, models=["raw", "linear"],
                   timezone="America/Los_Angeles", ax=axes[0])
plot.hourly_bias(df, models=["raw", "linear"],
                 timezone="America/Los_Angeles", ax=axes[1])
fig.savefig("local-hours.png", dpi=140)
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

Rebuild the overview and eight figures with `python examples/benchmark.py`. See the [generator](https://github.com/maohuayu/AtomCorrect/blob/main/examples/generate_demo.py), [configuration](https://github.com/maohuayu/AtomCorrect/blob/main/examples/config.yaml), [scores](https://github.com/maohuayu/AtomCorrect/blob/main/docs/assets/benchmark.csv) and [episode analysis](https://github.com/maohuayu/AtomCorrect/blob/main/docs/tutorials.md).

<a id="interval-guide"></a>

### How is the 90% prediction interval constructed?

After fitting the model, sort the 555 absolute prediction errors from the independent calibration block. The demo takes the value at rank ⌈(555 + 1) × 0.90⌉ = 501, yielding a radius of 11.22 µg/m³. Add and subtract this radius from the corrected concentration and clip the lower endpoint at zero.

| First test row · site 001, Jan 25 at 00:00 UTC | Concentration (µg/m³) |
|---|---:|
| Raw simulation | 37.34 |
| Linear correction | 50.86 |
| 90% prediction interval | 39.64–62.07 |
| Observation | 39.65 |

The observation sits just above the lower endpoint, so the interval covers it. Yet the raw prediction is closer to the observation for this hour. Assess point error and coverage separately. For each site, season or concentration range, report coverage alongside interval width and the number of usable pairs.

## Atmospheric plotting

[Explore 12 plots and export examples](https://github.com/maohuayu/AtomCorrect/blob/main/docs/plotting.md), including Taylor and target diagrams, hourly bias, residual autocorrelation and wind sectors. The annual example uses fictional sites and independent synthetic fields.

| Synthetic diagnostics | Synthetic comparisons |
|:---:|:---:|
| [![Hourly series](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/series.png)](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/series.png)<br>Hourly series | [![Observed vs predicted](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/density.png)](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/density.png)<br>Observed vs predicted |
| [![Interval calibration](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/calibration.png)](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/calibration.png)<br>Interval calibration | [![Model skill](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/skill.png)](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/skill.png)<br>Model skill |
| [![Temporal patterns](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/cycles.png)](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/cycles.png)<br>Temporal patterns | [![Spatial fields](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/field.png)](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/field.png)<br>Spatial fields |


## From separate scripts to one experiment

| Manual step | Recorded by AtomCorrect |
|---|---|
| Reconcile clocks and sites | UTC alignment, duplicate checks and unmatched counts |
| Rebuild masks for each learner | Shared time, space or joint partitions with excluded rows |
| Recompute errors and plots | Paired site, season, concentration and episode scores |
| Recover a past run | Input hashes, dependencies, YAML, fitted model and calibrator |

<picture>
  <img width="100%" alt="Pair records, split data, fit residuals and evaluate" src="https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/workflow-en.svg">
</picture>

- **Inputs** — station CSVs with station_id, time and sim or obs. Optional [CMAQ IOAPI](https://github.com/maohuayu/AtomCorrect/blob/main/examples/config_ioapi.yaml) nearest-cell extraction requires the netcdf extra.
- **Models** — 14 built-in choices including optional XGBoost, plus cloneable scikit-learn regressors. Fit observation minus simulation, then add the predicted residual and floor at zero.
- **Evaluation** — RMSE, MAE, MB (prediction minus observation), NMB, Pearson r, R², interval coverage, width and coverage gap. See the [workflow and assumptions](https://github.com/maohuayu/AtomCorrect/blob/main/docs/guide.md).
- **Limits** — retrospective episode labels use observed daily means. Check forecast-time feature availability, units and grid identity. Single holdouts cannot establish causal mechanisms or guarantee subgroup coverage.

<a id="output-guide"></a>

## Output file reference

| Task | File | What to check |
|---|---|---|
| Check alignment | `alignment_audit.json` | Missing observations, missing simulations and invalid values |
| Review split boundaries | `split_audit.csv` | Start, end and valid pairs in each partition |
| Trace an hourly correction | `test_predictions.csv` | Compare sim, obs, corrected and predicted_residual |
| Find an unusual CV prediction | `predictions.csv` | Filter by fold, station_id and time |
| Investigate episodes | `episodes.csv` and `phases.csv` | Peak bias, lag and error by phase |
| Prepare figures | `statistics.xlsx`, SVG and PNG | Verify the numbers and choose vector or raster output |
| Reproduce a run | `config.yaml` and `run_metadata.json` | Input hashes, dependencies, feature order and calibration radius |

## Frequently asked questions

**Why are so few observations paired?**

Check the meaning of each timestamp. For example, 08:00 in Beijing and 00:00 UTC describe the same instant. Avoid shifting timestamps twice when an offset is already present. Check whether a spreadsheet changed station `001` to `1`. Resolve duplicate station-hours with an explicit aggregation rule before fitting.

**Where is model.joblib after a comparison?**

The compare and cv commands generate point predictions and scores. Set the YAML model field to your chosen learner and use run with a new output directory to save a model and calibrator for predict. Reserve fresh data for the final evaluation if you used the test results to choose a learner.

**Which files should I send to a collaborator?**

Share the self-contained HTML or PDF produced by report for review. Include tables, configuration, data provenance and the commit hash for replication. The simpler HTML from run references neighboring images, so keep those images alongside it.

## Contribute and cite

Next priorities are multi-season validation, geographic transfer and calibration under dependence. Cite AtomCorrect contributors, the version or commit, and this repository.

[Roadmap](https://github.com/maohuayu/AtomCorrect/blob/main/ROADMAP.md) · [Contributing](https://github.com/maohuayu/AtomCorrect/blob/main/CONTRIBUTING.md) · [Citation](https://github.com/maohuayu/AtomCorrect/blob/main/docs/citation.md) · [CITATION.cff](https://github.com/maohuayu/AtomCorrect/blob/main/CITATION.cff) · [Changes](https://github.com/maohuayu/AtomCorrect/blob/main/CHANGELOG.md) · [Security](https://github.com/maohuayu/AtomCorrect/blob/main/SECURITY.md)
