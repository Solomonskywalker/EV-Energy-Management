# Implementation updates

This document records the research-method changes made after the initial paper-alignment audit.

## `src/ev_ems_research.py`

- Added online adaptive-conformal bounds with separate PV and EV miss feedback.
- The current measured PV and EV values are now the first optimization interval.
- Removed post-solve manual feasibility clipping; the first optimized action is executed directly.
- Added a binary battery-mode variable and HiGHS/SCIPY mixed-integer solve path so charging and discharging cannot occur simultaneously.
- The future horizon remains a persistent-information forecast assumption.

## `scripts/build_integrated_forecasts.py`

- Added an optional ACN-Data session loader and five-minute aggregation of measured charging-current time series.
- Supports both the normalized downloader format (`sessions`) and direct ACN-Data API responses (`_items`).
- The simulation remains the explicit fallback when no downloaded session file is supplied.
- Forecast provenance records whether EV demand was simulated or loaded from ACN-Data.

## `scripts/fetch_acn_data.py`

- Added an official ACN-Data time-series downloader with pagination.
- Reads `ACN_DATA_TOKEN` from the environment and never writes credentials.
- Real-data acquisition is not attempted without a registered token.
- Added a separate one-session Caltech measured-EV case study. Its five-minute
  demand series and summary are stored under `results/acn_case_study/`; the
  primary synthetic-EV outputs are intentionally unchanged.

## `scripts/audit_pv_data.py`

- Added a reproducible PV audit for counts, columns, missing values, duplicates, timestamp ranges, sampling intervals, and numeric ranges.
- The current audit output is under `results/data_audit/`.
- The audit does not declare the PV unit scale correct; that still requires official PVDAQ metadata verification.

## Statistical evidence

`src/statistical_evidence.py` and `scripts/statistical_evaluation.py` provide paired differences and block-bootstrap confidence intervals. They require replicate/block identifiers and refuse to produce inferential results from a single run. They now report both an overall replicate-clustered effect and separate rows for each scenario.

`scripts/run_statistical_experiments.py` runs repeated four-scenario controller
experiments for multiple seeds and writes a combined results file. It is
intentionally opt-in because a full replicate is computationally expensive.
Its `--max-rows` option is for pipeline smoke tests only and must not be used
for study conclusions.

## Tests and current limitations

`tests/test_ev_ems_research.py` contains ten passing tests, including adaptive-conformal update timing, ACN aggregation, and the explicit no-token fallback boundary. The primary experiment intentionally uses simulated EV demand. Publication-level inference still requires the full repeated runs to be executed and inspected.

Example real-data workflow:

```bash
export ACN_DATA_TOKEN='registered-api-token'
.venv/bin/python scripts/fetch_acn_data.py --site caltech --output dataset/raw/acn_data/caltech_sessions.json
.venv/bin/python scripts/run_aligned_experiment.py --rebuild --ev-sessions dataset/raw/acn_data/caltech_sessions.json
```
