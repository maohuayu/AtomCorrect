# Quickstart

From the repository root with Python 3.10+ in a fresh environment, run the v0.2.0 checkout.

```bash
python -m pip install -e .
python examples/generate_demo.py
atomcorrect run examples/config.yaml
```

The generator writes simulation.csv and observations.csv under examples, replacing those demo files. Keep your own inputs elsewhere. Paths in YAML resolve relative to the configuration. Choose a new output directory on every run.

Open **examples/results/report.html**. Check alignment_audit.json for unmatched keys and invalid concentrations, split_audit.csv for time ranges and paired counts, and metrics.csv for raw and corrected scores. The example should have 563 pairs in the overall test group. Inspect test_predictions.csv for missing observations and daily_pollution.csv for episode starts.

```bash
atomcorrect predict examples/results/model.joblib examples/simulation.csv predictions.csv --timezone UTC
```

This checks reuse on all simulation rows, including training times. Only independent rows are suitable for evaluation. Use trusted artifacts with matching dependencies. See [API](api.md) for mapped columns.

## Offline demo and comparison

After installing this checkout, run `atomcorrect demo` anywhere writable. Each run creates a unique directory. To name it, use `atomcorrect demo --output demo`. This writes synthetic inputs, a reproducible YAML, the normal linear run under `results/` and a four-way comparison under `comparison/`. No network or repository files are needed at runtime.

```bash
atomcorrect compare demo/config.yaml --output ranking
atomcorrect compare demo/config.yaml --models linear random_forest --output trees
```

Comparison uses the YAML input settings and split, leaves calibration rows unused and fits point models on paired training rows. It always includes raw simulation. The default learners are mean_bias, linear and random_forest. Install the xgboost extra to include xgboost explicitly. The YAML model field applies only to run. Output and station CSV arguments resolve from the working directory. Use new output paths.

## Cross-validation

```bash
atomcorrect cv demo/config.yaml --strategy time --folds 3 --gap-hours 24 --output rolling
atomcorrect cv demo/config.yaml --strategy space --folds 4 --output leave-one-out
atomcorrect cv demo/config.yaml --strategy joint --folds 3 --gap-hours 24 --output joint
```

CV replaces the YAML split. The time strategy divides sorted distinct UTC timestamps into K+1 nearly equal blocks by count. Block one initializes training. Each later block is tested once using all timestamps strictly before its start minus the gap. Irregular observations can produce unequal durations. Space shuffles sorted station IDs using the seed and assigns each station to one of K groups. Set K to the station count for leave-one-station-out. Joint crosses the K station groups with K time windows for K² fits per learner, withholding each test site's entire history. No test station-hour is scored twice.

For spatial separation, add `--stations sites.csv --buffer-km 10` to space or joint. Supply one row per station with station_id, lat and lon in decimal degrees. Preserve leading zeros. Training excludes stations within or exactly on the radius of any held-out site, using great-circle distance. Zero disables the buffer. The default gap is zero. Empty paired train or test sets raise an error.

The pooled leaderboard weights each held-out pair equally. Positive rmse_gain means lower RMSE than raw. Compare MAE and MB too. Use fold_metrics.csv for variation across folds, fold_audit.csv for UTC ranges, row counts and attrition, predictions.csv for paired estimates and metadata.json for input hashes. Excluded rows include future windows and buffers. Holdout scores used for selection require a separate final evaluation. These commands produce point scores only. Use run for calibrated intervals.

```python
from atomcorrect import compare, demo

root = demo()
compare(root / "config.yaml", root / "rolling", strategy="time",
        n_splits=3, gap_hours=24, models=["linear", "mean_bias"])
```

### California example

Run `python examples/equates/cross_validation.py --output epa_cv` from the checkout. This separate Q1 2019 experiment uses seed 42, three groups per active axis, a 24-hour temporal gap and a 10 km spatial buffer where applicable. It tests station transfer rather than assigning grid cells as in the fixed EQUATES benchmark.

| Protocol | Test pairs | Raw RMSE | Linear RMSE | Raw MAE | Linear MAE |
| --- | ---: | ---: | ---: | ---: | ---: |
| Rolling | 110277 | 5.95 | 5.75 | 3.52 | 3.78 |
| Spatial | 146032 | 6.58 | 6.26 | 3.80 | 3.73 |
| Joint | 110277 | 5.95 | 5.78 | 3.52 | 3.80 |

Errors are in µg/m³. Linear correction lowered pooled RMSE in all three protocols but increased MAE in the rolling and joint evaluations. The spatial protocol includes earlier dates, so absolute errors across rows cannot isolate the effect of withholding sites.
