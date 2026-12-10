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

The complete reproduction procedure, including the five-seed statistical run,
is documented in `../REPRODUCIBILITY.md`.

The checked manuscript-facing summary is `paper_ready_results.md`. The
scenario comparison figure is available as both `figure_5_ems_scenario_comparison.png`
and `figure_5_ems_scenario_comparison.pdf`; both are generated from the saved
summary CSV by `../scripts/plot_ems_scenario_comparison.py`.

## Separate measured-EV case study

The main synthetic-EV experiment is unchanged. A small, separate ACN-Data
demonstration uses one measured Caltech charging session on 2018-04-25. It is
provided as a demand-series result, not merged into the synthetic forecast or
MPC comparison:

- `acn_case_study/measured_ev_demand.csv`: PV and measured EV demand at five-minute resolution.
- `acn_case_study/summary.json`: provenance and summary statistics.
- `../dataset/raw/acn_data/caltech_single_session_2018-04-25.json`: source ACN-Data response.

The session contributes 28 nonzero five-minute intervals, 8.08 kWh of
measured demand, and a 3.63 kW peak under the documented 208 V three-phase
conversion. This result demonstrates real charging demand but is not a
representative fleet-level validation.
