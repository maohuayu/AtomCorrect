# Synthetic PM₂.₅ benchmark

Run `python examples/benchmark.py` from a checkout to regenerate figures and [scores](assets/benchmark.csv). Temporary inputs and fitted models are discarded. Run the [quickstart](quickstart.md) to keep the linear bundle. The notebook examples/tutorial.ipynb runs in a temporary directory with the tutorial extra installed.

The generator uses NumPy seed 42, four fictional stations and 30 hourly days in January 2023. Simulations combine daily and six-day cycles, site offsets and noise. Synthetic observations are max(0, 1.25 × sim + 4 + 0.8 × (temperature − 15) + Gaussian noise with SD 7). About 2.5% are randomly withheld. The linear relationship favours linear regression. These are software checks, with no field measurements or actual CMAQ outputs.

## What changed?

![Station 001 series](assets/series.png)

![Hexagon counts with a common colour scale](assets/density.png)

![Signed errors](assets/residuals.png)

## Does the result depend on model or station?

![Algorithm scores](assets/models.png)

![Site scores](assets/stations.png)

![Two consecutive high days at station 001](assets/episode.png)

## How often do observations fall outside?

![Misses highlighted in orange](assets/interval.png)

![Coverage and width](assets/calibration.png)

The [calibration table](assets/calibration.csv) varies the target on the same calibration block. At 90%, 497 of 563 test observations fall inside. The curve is descriptive. Choosing a target or model after inspecting this test block requires a fresh evaluation.
