# User guide

## Alignment

Station CSV keys are station_id (string, preserve leading zeros) and time (ISO dates with a clock). Provide sim and optional numeric features in the simulation file, obs in the observation file. Use columns: {site: station_id, timestamp: time, mass: sim} to map source names. Set timezone per source for naive times. Explicit offsets take precedence. Resolve repeated local hours with offsets and reconcile hour-start versus hour-end conventions before import.

Values are multiplied by each source's positive scale. Set unit and daily_threshold consistently. Convert fill codes beforehand. Duplicate keys raise errors. Invalid concentrations (negative or nonfinite) become missing. Finite simulations survive missing observations. No temporal interpolation occurs.

For IOAPI install `python -m pip install -e '.[netcdf]'`. Adapt examples/config_ioapi.yaml. Provide a mass variable, matching GRIDCRO2D LAT/LON, common TFLAG and station_id,lat,lon in degrees. The nearest centre uses spherical distance. Specify max_distance_km to reject distant matches. Check projection, cell identity, layer, units and averaging convention yourself. There is no aerosol reconstruction, vertical interpolation or extra gridded feature ingestion.

## Choose a generalization question

![Experiment stages](assets/workflow.svg)

- **time** (default) orders distinct UTC timestamps globally. The first 60% train, next 20% calibrate, final 20% test. Boundaries use integer truncation. Station identities may recur.
- **space** assigns entire stations to one role across all dates. Fractions are unused. This measures transfer to unseen sites during overlapping periods.
- **joint** keeps only intersections of matching time blocks and site roles. Remaining rows carry the excluded label in aligned_data.csv. This reduces sample size. Check each block before interpreting scores.

Replace the split section in examples/config.yaml to train on 001 and 002, calibrate on 003 and test on 004.

```yaml
split:
  strategy: joint
  calibration_stations: ["003"]
  test_stations: ["004"]
  train_fraction: 0.6
  calibration_fraction: 0.2
```

These are individual holdouts. Preselect stations and periods, keep nearby or co-located instruments together as needed, and repeat across folds yourself. No geographic buffer is enforced. For forecasting, verify issue times and lag windows externally. Never provide observation-derived fields, future summaries or features preprocessed on all partitions. Tune within training data only.

## Interpret the report

The learner fits observation minus simulation using simulation, UTC sine/cosine hour and optional features. Median imputation fits on training pairs. Corrected concentrations are floored at zero. predicted_residual records the applied change after clipping. MB has the opposite sign convention. R² uses observed variance, can be negative and is undefined for constant observations.

Daily means weight valid paired local clock hours equally. The default high day requires at least 20 distinct hours and a mean ≥75 in the configured units. Consecutive high days per site form an episode, including single days. Gaps break episodes. Counts use UTC offsets to distinguish repeated hours. Edge days may be incomplete. These retrospective labels use paired data and have no regulatory status. Hourly bins use the same numeric cut, separately from daily means. Seasons are DJF/MAM/JJA/SON. Group metrics weight paired records, including sub-hourly records.

For n finite calibration errors, use the absolute error at one-based rank ceil((n+1) × target). A rank above n raises an error. Lower limits stop at zero. PICP counts inclusive hits, MPIW averages widths, coverage_gap is PICP minus target in fractions. Report interval_n. Serial dependence, spatial dependence and distribution shifts can break exchangeability. Marginal coverage does not ensure station or episode coverage.
