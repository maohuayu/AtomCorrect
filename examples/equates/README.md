# California hourly PM₂.₅ benchmark

From the repository root, install the checkout and run the offline experiment.

```bash
python -m pip install -e .
python examples/equates/benchmark.py --output examples/results_equates
```

Choose an empty directory. The script fits three residual models per protocol. It writes the held-out predictions, scores, split audit, paired resampling estimates, daily means, dependency versions and figure. Compare to [reference](reference/) and see the [protocol](../../docs/equates.md). Use the reference versions for close reproduction. Floating-point and tree fits may vary between environments.

## Data provenance and reuse

The three compressed files are a derived subset of **US EPA (2025), EQUATES Evaluation Data — 01/01/2002–12/31/2019 12 km CONUS, UNC Dataverse V1**, [doi:10.15139/S3/YJTJ1F](https://doi.org/10.15139/S3/YJTJ1F). Also cite [Foley et al. (2023)](https://doi.org/10.1016/j.dib.2023.109022) as requested in the [archive README](https://cmas-equates.s3.amazonaws.com/equates-site-compare/readme.html).

The [EPA download and licensing page](https://www.epa.gov/cmaq/data-download-step-2) lists unrestricted use. The repository MIT license covers code. The subset and benchmark are independent transformations by AtomCorrect contributors. EPA has not reviewed these transformations.

[Manifest](data/manifest.json) gives source URLs, hashes and counts. Each CSV has one row per retained station-hour. IDs are strings. Coordinates are degrees, row and col identify the 12US1 cell, time is UTC hour start, obs and sim are µg/m³, monitors counts retained input records. This subset is not a complete inventory of California instruments.

## Optional rebuild from the original files

Allow roughly 3 GB of download and cache space. Keep the cache outside the repository.

```bash
python examples/equates/prepare.py --cache ../equates-cache --output ../equates-rebuilt
```

Source files use cache names 01.csv, 02.csv and 03.csv. Reuse only the original, unmodified objects. The script checks upstream SHA-256 hashes. Compare the resulting manifest with data/manifest.json. CSV hashes refer to uncompressed bytes so gzip headers do not affect verification.
