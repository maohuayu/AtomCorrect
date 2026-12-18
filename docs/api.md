# API reference

## atomcorrect.run(config, *, estimator=None)

Pass a YAML path. Returns the output directory as a Path. A nonempty output raises FileExistsError. Invalid partitions or insufficient calibration pairs raise ValueError. The optional estimator overrides the YAML model. Supply a cloneable, joblib-serializable scikit-learn regressor predicting a finite 1-D residual vector. Record its parameters and source independently for reproducibility.

```python
from atomcorrect import run
from sklearn.linear_model import Ridge

out = run("examples/config.yaml", estimator=Ridge(alpha=1.0))
```

## atomcorrect.fit_experiment and atomcorrect.predict_frame

Run this example in Python without a YAML file. Each row represents one
station and one hour. Use unique station/time pairs, timezone-aware timestamps
and matching concentration units for simulations and observations.

```python
import numpy as np
import pandas as pd
import atomcorrect as ac

t = pd.date_range("2023-01-01", periods=720, freq="h", tz="UTC")
sim = 30 + 10 * np.cos(2 * np.pi * t.hour / 24)
frame = pd.DataFrame({
    "station_id": "007", "time": t, "sim": sim, "lon": 113.0,
    "obs": sim + 3 + np.random.default_rng(42).normal(size=len(t))
})
train = frame.iloc[:600].copy()
future = frame.iloc[600:].drop(columns="obs")
exp = ac.fit_experiment(train, model="ridge", time_encoding="solar",
                        calibration="cqr", coverage=0.9)
pred = ac.predict_frame(exp.bundle, future)
print(pred[["corrected", "predicted_residual", "lower", "upper"]].head())
print(exp.metrics)
```

The experiment splits the supplied training frame internally. Use
`exp.predict(future)` for the same inference or `exp.save("results")` in a fresh
directory. Pass a trusted model.joblib path or a bundle to predict_frame.
Supply canonical columns and training units directly for in-memory data.

### Solar time and station files

Set `time_encoding: solar` at the YAML top level. Include longitude in degrees
east from -180 to 180 in both training and prediction files. Set
`simulation.columns: {longitude: lon}` inside the corresponding nested YAML
mapping if the source header is longitude. Longitude controls local mean
solar time and weekend rollover. Add lon to features only to use it as a
separate regressor. Local civil time uses an IANA zone such as Asia/Shanghai.

## atomcorrect.compare_frame

Continue with the same train frame to compare identical held-out pairs.

```python
comparison = ac.compare_frame(train, models=["linear", "ridge"],
                              strategy="time", n_splits=3, gap_hours=24,
                              time_encoding="solar")
print(comparison.leaderboard)
```

For multi-site data, choose space or joint and set
`group_col=("grid_row", "grid_col")` to hold out entire grid cells.
Each station must belong to one group. Supply at least n_splits groups.

## Interval calibration and paired gains

- `calibration="split"` uses a common absolute-error radius.
- `calibration="normalized"` scales the radius with the prediction.
- `calibration="cqr"` fits lower and upper conditional quantiles on training
  rows and uses held-out calibration scores to adjust their endpoints.
  Nominal coverage does not ensure coverage within each weather type.

Use `ac.winkler_score(observed, lower, upper, coverage=0.9)` to penalize
interval width and misses. Lower scores are better. Use
`ac.paired_bootstrap(observed, raw, corrected, timestamps=times, block_size=24)`
for synchronized hourly panels. See [sampling assumptions](panel.md).

## atomcorrect.predict_csv(artifact, simulation, timezone=None, *, scale=None, columns=None)

Omitted timezone, scale and column mappings inherit saved training defaults where available. Returns a sorted DataFrame with station keys, valid simulations, additional features, corrected, predicted_residual, lower and upper. No observations are required. Map source column names to canonical names with a dictionary. Supply the same units and feature definitions as training. Loading joblib may execute code. Use only your own trusted files.

## atomcorrect.metrics(observed, predicted, lower=None, upper=None, *, coverage=None)

Equal-length vectors produce n, rmse, mae, mb, nmb_pct, r and r2. Both bounds add interval_n, picp and mpiw. Nonfinite pairs are omitted. Undefined statistics return NaN. Empty point samples and reversed valid intervals raise ValueError.

## atomcorrect.SplitConformal(coverage=0.9)

```python
from atomcorrect import SplitConformal, metrics

cal = SplitConformal(.75).fit([5, 6, 9], [4, 8, 8])
lo, hi = cal.predict([7, 9])
print(metrics([6, 12], [7, 9], lo, hi))
```

The fitted radius_ and n_ store the selected score and calibration count. Use nonnegative predictions.

## atomcorrect.validation.partition(frame, strategy="time", train_fraction=.6, calibration_fraction=.2, calibration_stations=None, test_stations=None)

Returns a Series aligned to frame.index. Supply unique station_id and UTC time keys and quoted station lists for space or joint. See [partition semantics](guide.md).

## Atmospheric plotting

See the [plotting gallery](plotting.md) for all twelve plotting functions, three diagnostic tables and export examples.

## Diagnostic reports

[Diagnostics and reports](diagnostics.md) documents air_metrics, event_scores, diagnose, detect_episodes, analyze_episodes, write_report and report with examples and definitions.
