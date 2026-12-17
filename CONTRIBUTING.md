# Contributing

Use a topic branch and a clean Python 3.12 environment. From the repository root run

```bash
python -m pip install -e '.[dev,docs,tutorial,netcdf,xgboost]'
ruff check src tests examples
pytest --cov=atomcorrect
mkdocs build --strict
jupyter-execute examples/tutorial.ipynb
python examples/benchmark.py
```

The last command replaces the gallery. Review numerical changes separately from rendering differences. Rebuild vector art with `python examples/identity.py`. For a local docs preview run `mkdocs serve`. For deployment choose GitHub Actions as the Pages source. Only main deploys.

Keep fixes small. Include a failing synthetic case for bugs. For new predictors document issue-time availability and prove test labels cannot affect training or calibration. For new readers include units, invalid values and clock conventions. Submit a PR with verification details. Follow [community rules](CODE_OF_CONDUCT.md).
