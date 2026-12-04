# Results

Generated experiment outputs are kept here and are not mixed with source
code. The existing historical PV figure is under `figures/`.

Run the reproducible pipeline from the repository root:

```bash
.venv/bin/python scripts/run_aligned_experiment.py
```

The runner creates `ems_integrated_forecasts.csv` and the `aligned_mpc/`
outputs. If the input forecast file is absent, it first runs
`scripts/build_integrated_forecasts.py`, whose provenance and configuration are
recorded under `colab_reproduction/`.
