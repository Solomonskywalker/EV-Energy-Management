# Adaptive Uncertainty-Aware Energy Management for Solar-Powered EV Charging

This repository contains a reproducible, simulation-based implementation of
the paper's proposed PV-powered EV charging energy-management framework. The
current implementation is an aligned simulation study: it tests the
hypothesis with simulated EV demand, but it does not establish universal
operational superiority of adaptive uncertainty.

## What is implemented

- Separate 100-tree Random Forest forecasts for PV generation and simulated EV
  demand, using hour, month, day-of-year and day-of-week features with a
  chronological 80/20 split.
- Separate PV and EV rolling absolute-residual intervals. At time *t*, the
  adaptive interval uses only the preceding 288 observed residuals; the fixed
  interval is calibrated once from the initial 288-row calibration block.
- An online adaptive-conformal interval implementation is available separately
  from the rolling-quantile baseline.
- A 12-step, one-hour mixed-integer receding-horizon MPC with explicit PV, battery,
  grid, curtailment and unmet-demand variables.
- Realized dispatch with power-balance checks, battery energy limits,
  efficiency losses and grid recourse. Terminal SoC is a soft objective and
  final energy is reported explicitly.
- Four controlled scenarios: baseline, PV actuals multiplied by 0.60, EV
  actuals multiplied by 1.50, and both shifts. Forecasts and calibration are
  held unchanged so the shifts expose changing forecast-error conditions.
- Independent validation of all saved trajectories before the aligned
  manuscript copy is generated.
- PV source auditing, optional ACN-Data measured EV-session ingestion, and
  paired block-bootstrap utilities are included.

## Current evidence and limitations

The supplied PVDAQ data contain PV measurements but no measured EV charging
demand, so EV demand is simulated and must never be described as measured.
The experiment also uses a legacy processed PV series whose channel scale and
historical cleaning policy have not been independently verified. Values below
zero or above the 51.84 kW metadata threshold are excluded, not silently
capped; this threshold does not prove the meter's scale.

The selected continuous block contains 3,753 observations: 3,002 training and
751 test observations. The operational comparison uses 288 calibration rows
and 463 evaluation rows for each scenario and strategy. The current results
show zero unmet demand and measurable but small strategy differences; adaptive
uncertainty does not consistently outperform fixed uncertainty. Adaptive interval coverage can
change after a shift, but that is not evidence of lower cost or better
renewable utilisation. Longer multi-period evaluation, verified PV units and
measured or externally validated EV demand are still required before making a
publication-level effectiveness claim.

The real-data path requires a registered `ACN_DATA_TOKEN` and an explicit
session file; otherwise the documented simulated-demand fallback is used.
The full five-seed statistical outputs are stored under
`results/statistical_replicates/` and `results/statistical_evidence_*.csv`.
The repeated analysis remains limited by the number of independent seed
replicates and does not replace PV-unit verification or sensitivity analysis.

## Reproduce the aligned experiment

From the repository root:

```bash
.venv/bin/python scripts/run_aligned_experiment.py --rebuild
.venv/bin/python -m pytest -q
.venv/bin/python scripts/align_paper.py
```

The first command rebuilds the integrated forecast input and writes the full
comparison to `results/aligned_mpc/`. The second validates the implementation.
The third independently checks all 12 saved trajectories and creates
`paper_implementation_aligned.docx` without changing the supplied source
paper. Use `--max-rows 100` only for a short smoke run; smoke outputs are not
the study results.

## Outputs

- `results/colab_reproduction/forecast_metrics.csv`: held-out forecast metrics
  and `forecast_config.json`: data and feature provenance.
- `results/ems_integrated_forecasts.csv`: the forecast input consumed by the
  MPC runner.
- `results/aligned_mpc/<scenario>/`: interval-enriched inputs, three strategy
  trajectories, operational summaries, regime summaries, configuration and a
  comparison plot.
- `results/aligned_mpc/all_scenarios_summary.csv`: the complete 4 × 3
  scenario/strategy comparison.
- `paper_implementation_aligned.docx`: generated review copy with executable
  methods, results and limitations appended; the original DOCX is preserved.

## File guide

- `src/ev_ems_research.py`: reusable EMS configuration, interval calibration,
  MPC dispatch, realized battery bookkeeping and metrics.
- `scripts/build_integrated_forecasts.py`: continuous-block selection,
  simulated EV profile, Random Forest training and forecast provenance.
- `scripts/run_aligned_experiment.py`: four-scenario, three-strategy runner.
- `scripts/align_paper.py`: trajectory validator and manuscript-copy builder.
- `scripts/audit_pv_data.py`: reproducible PV source-quality audit.
- `scripts/fetch_acn_data.py`: official ACN-Data downloader; requires
  `ACN_DATA_TOKEN`.
- `scripts/statistical_evaluation.py` and `src/statistical_evidence.py`: paired
  block-bootstrap summaries for repeated experiments.
- `scripts/run_statistical_experiments.py`: opt-in repeated-seed experiment
  driver that creates the input required for statistical evidence.
- `tests/test_ev_ems_research.py`: leakage, PV QC, horizon, grid-recourse and
  energy-conservation tests.
- `PROJECT_STATUS.md`: implementation status, demonstrated findings and
  remaining publication requirements.
- `IMPLEMENTATION_UPDATES.md`: file-by-file record of the research-method
  changes.
- `REPRODUCIBILITY.md`: exact protocol, commands, outputs, and interpretation
  safeguards.
- `notebooks/archive/inspect_original.ipynb`: retained exploratory provenance;
  the scripts above are the canonical reproducible workflow.

## Data and environment

Install dependencies with:

```bash
python -m pip install -r requirements.txt
```

The raw and legacy processed datasets are retained for provenance. Check
dataset licensing and redistribution permissions before publishing them.

## License

See `LICENSE`. Dataset licensing and usage conditions may be separate from the
repository license.
