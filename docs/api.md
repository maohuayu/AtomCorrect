# API reference

## atomcorrect.run(config, *, estimator=None)

Pass a YAML path. Returns the output directory as a Path. A nonempty output raises FileExistsError. Invalid partitions or insufficient calibration pairs raise ValueError. The optional estimator overrides the YAML model. Supply a cloneable, joblib-serializable scikit-learn regressor predicting a finite 1-D residual vector. Record its parameters and source independently for reproducibility.

```python
from atomcorrect import run
from sklearn.linear_model import Ridge

out = run("examples/config.yaml", estimator=Ridge(alpha=1.0))
```

## atomcorrect.predict_csv(artifact, simulation, timezone, *, scale=1.0, columns=None)

Returns a sorted DataFrame with station keys, valid simulations, additional features, corrected, predicted_residual, lower and upper. No observations are required. Map source column names to canonical names with a dictionary. Supply the same units and feature definitions as training. Loading joblib may execute code. Use only your own trusted files.

## atomcorrect.metrics(observed, predicted, lower=None, upper=None)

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
