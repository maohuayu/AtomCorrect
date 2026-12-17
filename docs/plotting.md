# Atmospheric plotting gallery

Use a development checkout with the [quickstart](quickstart.md) results. These functions accept pandas DataFrames, so you can also bring your own predictions. Import with `from atomcorrect import plot` or `import atomcorrect.plotting as plot`. All twelve plots return a Matplotlib Axes. Pass `ax=` for custom panels. Taylor and wind plots require polar axes.

```python
import pandas as pd
import matplotlib.pyplot as plt
from atomcorrect import plot

df = pd.read_csv("examples/results/test_predictions.csv",
                 dtype={"station_id": str}, parse_dates=["time"])
fig = plt.figure(figsize=(10, 4.5), layout="constrained")
plot.taylor(df, ax=fig.add_subplot(121, projection="polar"))
plot.target(df, ax=fig.add_subplot(122))
fig.savefig("diagnostics.pdf", bbox_inches="tight")
plt.close(fig)

ax = plot.hourly_bias(df, timezone="Asia/Shanghai")
ax.figure.savefig("hourly.png", dpi=400, bbox_inches="tight")
print(plot.skill_table(df))
```

Use one consistent concentration unit. The default label is µg m⁻³. The unit argument changes labels only. Multi-model functions take `models=("sim", "corrected")` by default. They use the intersection of finite values across obs and all selected models. To compare separate single-model panels fairly, filter the input to common pairs first. Pooled statistics weight each record equally.

## Model diagnostics

![Model comparison on generated test pairs](assets/skill.png)

- `taylor(df)` plots the population standard deviation ratio against the angle arccos(r). The outer ticks show r. Dashed contours give centred RMS error divided by observed SD. Negative correlations extend the diagram to 180°. A constant series has undefined correlation.
- `target(df)` plots signed centred RMS error horizontally and mean prediction minus observation vertically. The horizontal coordinate is negative when the model has less variance. The distance from zero equals RMSE. Inspect values with `skill_table(df)`.
- `quantile_bias(df)` subtracts marginal observed quantiles from model quantiles at percentiles 1–99. It does not compare individual events.
- `conditional_quantiles(df, model="corrected", bins=10, min_count=5)` groups predictions into equal-width bins. The curve shows median observations at the mean prediction per bin. The band spans observed deciles 1–9, not a calibrated prediction interval.

The synthetic linear benchmark favours linear correction. Both diagrams can show high correlation despite a substantial mean bias. Interpret them together.

## Local time and residuals

![Time diagnostics on synthetic data](assets/cycles.png)

Use unique station_id and timezone-aware time keys. Use UTC timestamps in CSV files. Local plots default to UTC and accept a timezone name. For a single station preserve leading zeros when reading IDs.

```python
zone = "Asia/Shanghai"
plot.episode(df, station="001", start="2023-01-26", end="2023-01-28", timezone=zone)
plot.diurnal_cycle(df, timezone=zone)
plot.hourly_bias(df, timezone=zone)
plot.residual_acf(df, max_lag=48)
print(plot.lag_table(df, max_lag=48))
```

- Episode limits include the start and exclude the end. Naive limits use the requested timezone. Gaps longer than one hour break the lines. Select dates from daily_pollution.csv.
- Diurnal curves show hour-specific means. Hourly error bands show the middle 50% of signed errors around the median.
- Lag correlations pool within-site pairs separated by exact elapsed hours. Check n at each lag. Missing timestamps are never compressed. Persistent site offsets can contribute to pooled correlation.

## Spatial, wind and seasonal context

![Synthetic 2024 fields](assets/field.png)

The short January benchmark cannot support annual analysis. This plate uses independent synthetic 2024 fields with fictional coordinates, a prescribed wind response and imposed seasonal bias. The station panel uses all 16 sites. Other panels use S01. This example does not evaluate a trained model.

- `spatial_bias(data, model="sim", labels=True)` requires fixed lat and lon in degrees per station_id. Join a station table with `df.merge(sites, on="station_id", validate="many_to_one")`. Points show site means without interpolation or a geographic projection. Use the same positive `limit` across bias maps to fix symmetric colour bounds.
- `wind_polar(data, value="obs", min_count=5)` requires ws in m/s and meteorological wind-from direction wd in degrees clockwise from north. Default bins have 16 sectors centred on compass directions and speed edges 0, 1, 2, 3, 4, 6, 8, 12. Zero speeds and out-of-range speeds are omitted. Intervals include their left edge and the final bin also includes its right edge. `means, counts = plot.wind_bins(data)` returns speed-by-direction arrays. Low-count cells are blank. This descriptive plot cannot establish source attribution.
- `pollution_calendar(data, 2024, station="S01", min_hours=20)` averages within local hours before daily averaging. Blank cells indicate invalid dates or inadequate observations. Repeated hours with distinct UTC offsets count separately.
- `month_hour(data, model="sim")` shows signed mean bias by local month and hour across available years. Empty cells remain blank.

## Reproduce the figures

Run `python examples/atmospheric_plots.py --output gallery` to generate all three plates from scratch. The first two run the [synthetic benchmark](tutorials.md) linear configuration. The third uses the seeded generator in the same script. Omit the output flag to update the documentation images.

Method references include [openair Taylor diagrams](https://openair-project.github.io/book/sections/model-evaluation/taylor-diagram.html), [target diagram geometry](https://ctan.stat.unipd.it/web/packages/modelskill/vignettes/summary-diagrams.html) and [directional binning](https://openair-project.github.io/book/sections/directional-analysis/polar-freq.html).
