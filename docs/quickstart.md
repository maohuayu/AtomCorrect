# Quickstart

From the repository root with Python 3.10+ in a fresh environment, run the development checkout.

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
