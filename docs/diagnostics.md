# Diagnostics and reports

[Open the five-page California example](assets/EQUATES_spatial_report.pdf)

## Choose an input

From a checkout installed with `python -m pip install -e .`, choose **one** of the following. Use new output directories. Existing files are never intentionally replaced.

* **New experiment.** Run `python examples/generate_demo.py` and then `atomcorrect report examples/config.yaml`. Training uses the normal pipeline. Open examples/results/analysis/report.html. The original lightweight report remains at examples/results/report.html.
* **Completed experiment.** Run `atomcorrect report examples/results --output review`. This reads saved test predictions, metadata and audits. It does not reload a pickle or refit the learner. The output option controls the report directory only.
* **Independent evaluation.** Run `python examples/equates/benchmark.py` once. Then run `atomcorrect report examples/equates/space_report.yaml` for the spatial test and `atomcorrect report examples/equates/report.yaml` for the March test. Each YAML points to a different held-out file.

For your own prediction CSV, use this YAML shape. Paths are relative to the YAML. Model names are literal column names. Omit intervals for point-only predictions. Extra weather fields can be grouped even if they were not used to fit the model.

```yaml
predictions: paired.csv
output: review
report:
  title: Site holdout
  models: [sim, corrected]
  timezone: Asia/Shanghai
  unit: µg/m³
  threshold: 75
  min_hours: 20
  cuts: [15, 35, 75, 115, 150]
  meteorology:
    wind_speed: [1, 3, 5]
  intervals:
    corrected: [lower, upper]
  coverage: 0.9
  max_lag: 48
```

The CSV must have station_id, timezone-aware time (prefer UTC), obs and each model. Keep IDs as strings. If split is present, only test rows are accepted. Provide actual out-of-sample predictions. A file without split cannot be checked for training leakage. Use one concentration unit for data, thresholds and bounds. Unit labels do not convert data.

## Python interface

```python
import pandas as pd
import atomcorrect as ac

df = pd.read_csv("examples/results/test_predictions.csv",
                 dtype={"station_id": str}, parse_dates=["time"])
options = dict(timezone="Asia/Shanghai", threshold=75, min_hours=20)
days = ac.detect_episodes(df, **options)
events = ac.analyze_episodes(df, **options)
tables = ac.diagnose(df, meteorology={"temperature": [12, 15, 18]}, **options)
print(tables["contingency"])
print(events["episodes"][["station_id", "start", "model", "peak_bias", "lag_h"]])
ac.write_report(df, "independent_report", **options)
```

Use `ac.report(path, output=...)` for the CLI workflow. Reports support one to six named model columns. The diagnostics functions accept a models list. By default detect_episodes needs observations only. The other functions compare sim and corrected on common finite nonnegative records. Pass the same models to detect_episodes to reproduce the comparison mask.

## Read the report

The PDF includes overall skill, exact-hour correlations, conditional interval coverage, event detection, the highest observed episode, station and day/night differences. The final phase page appears only when observed episodes qualify. HTML embeds all figures and previews the first 100 rows of each table. Full CSVs and statistics.xlsx contain the following tables.

| Table | Interpretation |
| --- | --- |
| quality, settings | Input and retained rows, sites, eligible days, episodes and configuration |
| alignment, split | Input and partition audits for pipeline experiments |
| metrics | Overall, site, local year, year-month, season, clock hour, day/night, observed concentration, daily class and optional weather groups |
| lags | Within-site exact elapsed-hour residual correlation and pair counts pooled across stations |
| daily | Local daily concentration means, number of paired clock hours and observed episode ID |
| contingency | Counts and binary scores across all eligible station-days |
| episodes | Per-site start and end, retained days and hours, hourly peaks, timing errors and skill |
| phases | Paired metrics within each observed window, by event and model |

Day is 06:00–17:59 local time. Seasons follow DJF, MAM, JJA and SON. Bins include their left edge. Missing meteorology is excluded only from its own grouping. Record-level metrics weight each retained record equally. For subhourly inputs, preaggregate to hours for direct comparison with episode means. Interval statistics additionally require finite bounds. Coverage gap is empirical minus nominal coverage. Grouping by observed outcome is retrospective and does not establish conditional guarantees.

## Event convention

Daily means weight local clock hours equally after averaging within each hour. Repeated hours with distinct offsets count separately. Observed means at or above threshold form runs of consecutive eligible dates within a station. Missing or incomplete days break a run. One-day runs are retained. Boundary episodes may be truncated. These labels are descriptive, not regulatory determinations.

Peaks use the first maximum for ties inside the observed event. Peak bias is predicted maximum minus observed maximum. Lag in elapsed hours is positive for late predictions. A model peak outside the window is not searched for. The peak phase instead scores predictions at the observed peak hour. Pre-peak and post-peak windows do not imply monotonic change. Background and recovery use the adjacent eligible non-event day when available. A shared adjacent day can contribute to two episodes. No missing phase is imputed.

![Observed phase comparison for California](assets/episode_phases.png)

For the [EQUATES](equates.md) spatial test, the illustrative daily threshold of 35 µg/m³ and minimum 20 valid hours identify 19 of 1,533 eligible station-days, grouped into 10 site episodes. Linear correction reduces pooled RMSE from 7.67 to 7.40 µg/m³ but detects none of the 19 days. Raw CMAQ detects one. The March temporal test has no qualifying days, even though 110 station-hours meet the same numeric cutoff. Do not interpret undefined detection rates as zero.

## Metric conventions

`air_metrics(obs, pred, lower=None, upper=None)` extends the existing metrics. Write O for observed concentration, P for prediction and e = P − O. Undefined denominators return NaN.

- IOA uses original squared Willmott agreement, 1 − Σe² / Σ(|P − mean(O)| + |O − mean(O)|)².
- FAC2 is the fraction with 0.5 ≤ P/O ≤ 2 among O > 0. NME (%) is 100 Σ|e| / ΣO.
- MFB and MFE (%) average 200 e/(P + O) and its absolute value, omitting zero sums. fac2_n and fractional_n record denominators.
- CRMSE is the population standard deviation of e. For the separate systematic decomposition, regress P on O with an intercept for evaluation only. Systematic RMSE compares the fitted line to O. Unsystematic RMSE compares P to that line. Their squares sum to MSE. Both are undefined with constant O. This decomposition does not identify causes.
- `event_scores(obs, pred, threshold)` counts hits H, misses M, false alarms F and correct negatives. POD = H/(H+M), FAR = F/(H+F), CSI = H/(H+M+F). FAR is the false alarm ratio. These are day-level scores in reports, not matched-event scores.

Keep reports private if station identifiers or input metadata are restricted. Only the public EPA example is included here.
