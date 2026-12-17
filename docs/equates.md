# California PM₂.₅ benchmark

**Does a correction learned in January transfer to March?** On these data, all three fitted models increased March RMSE. A separate holdout at unseen sites over overlapping dates gave smaller RMSE for linear correction, but slightly higher MAE. A better fit to one validation design did not carry over to the others.

![Daily station-hour averages and paired error differences](assets/equates.png)

## Reproduce offline

From the repository root, run the following in a clean Python environment. The public subset is included in the checkout.

```bash
python -m pip install -e .
python examples/equates/benchmark.py --output examples/results_equates
```

Use a fresh output path. See the [source files and rebuild instructions](https://github.com/maohuayu/AtomCorrect/tree/main/examples/equates) and [reference tables](https://github.com/maohuayu/AtomCorrect/tree/main/examples/equates/reference). The left panel averages available paired station-hours by UTC day. Uneven availability changes the contribution of individual sites. The right panel shows corrected minus raw RMSE.

## Source and quality control

The [EPA EQUATES evaluation archive](https://doi.org/10.15139/S3/YJTJ1F) supplies pre-matched AQS observations and CMAQ v5.3.2 simulations. The run evaluates post-processing, not grid extraction. It is a historical simulation study, not an operational forecast. See the [dictionary, Table 13](https://cmas-equates.s3.amazonaws.com/EQUATES_Data_Dictionary_for_CMAS_Data_Warehouse.pdf) and [Foley et al. (2023)](https://doi.org/10.1016/j.dib.2023.109022).

- Keep California AQS IDs beginning with 06 from the January–March 2019 hourly files. Use PM25_TOT_ob and PM25_TOT_mod, both in µg/m³. The latter uses a 2.5 µm cutoff. Local standard time is fixed at UTC−8, including March. The retained span begins at 08:00 UTC on January 1 and ends at 23:00 UTC on March 31.
- Exclude nonfinite and negative concentrations including the −999 sentinel. This also removes 9,572 other negative observation records and can bias low concentrations upward. The source includes rows for other pollutants, so the sentinel count is not a PM₂.₅ monitor outage rate.
- Average valid same-site, same-hour monitor observations once after checking shared model value, grid cell and coordinates. This gives 146,032 station-hours at 76 sites in 73 cells from 157,605 valid monitor records. No gap filling or upper-tail trimming is performed.

## Three separate tests

| Protocol | Training pairs | Calibration pairs | Test pairs | Test sites | Excluded |
|---|---:|---:|---:|---:|---:|
| Time | 49,390 | 45,470 | 51,172 | 76 | 0 |
| Space | 80,227 | 25,640 | 40,165 | 22 | 0 |
| Joint | 27,493 | 7,894 | 14,409 | 22 | 96,236 |

Time assigns January, February and March in UTC to training, calibration and testing respectively. All available sites contribute, so site membership can vary. Space hashes the string row:col with SHA-256 and takes the integer remainder modulo five. Buckets 0–2 train, 3 calibrates and 4 tests. Grid cells never cross spatial partitions. Adjacent cells can still be correlated. Joint retains only records where month and cell roles agree. The three test sets overlap and differ in composition. Compare models within each row.

Each learner fits observed minus simulated PM₂.₅ from simulation and UTC hour sine and cosine. The mean model learns a constant offset. The forest uses 200 trees, minimum leaf size five and seed 42. Concentrations are clipped at zero. No tuning or model selection is performed. Ordinary split conformal intervals use absolute calibration errors and a 90% target.

## Results

| RMSE (µg/m³) | Raw CMAQ | Mean bias | Linear | Random forest |
|---|---:|---:|---:|---:|
| Time | 4.884 | 5.284 | 5.317 | 5.779 |
| Space | 7.665 | 7.490 | 7.401 | 7.642 |
| Joint | 4.977 | 5.523 | 5.447 | 5.901 |

January mean raw bias was −3.029 µg/m³ and March bias was −0.844. Adding the January offset changed March bias to +2.185. In the spatial test linear correction reduced RMSE by 0.264 but raised MAE from 3.929 to 4.025 µg/m³.

For each scenario the benchmark draws 2,000 samples of UTC days with replacement, keeping sites and methods together. It recomputes pooled RMSE from sums of squared errors and counts. The 2.5th and 97.5th percentiles describe test-day variability conditional on the fitted models. They omit refitting, different spatial folds and dependence across days.

**Tail diagnostic.** Linear interval coverage was 88.44% overall in March but 0/110 among station-hours with observed PM₂.₅ ≥35 µg/m³. Raw and linear RMSE in that subset were 52.30 and 49.53 µg/m³. The threshold defines an exploratory hourly subset, not a daily standard. Conditioning on the observed outcome selects extremes and the records need not be independent. Marginal coverage does not imply coverage for these hours.

One quarter in one state cannot establish multi-year performance or transfer to another region. Report these failures alongside improvements. The files scores.csv and partitions.csv provide the exact denominators, station metrics, bias, correlation, R², coverage and mean interval width.
