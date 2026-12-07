# Project status

## Implemented and verified

The executable pilot now covers the paper's proposed workflow:

- PV and simulated EV demand are forecast separately with chronological
  Random Forest models and saved MAE, RMSE and R² metrics.
- Fixed and adaptive PV/EV intervals are calibrated from past residuals only;
  the current observation cannot influence its own interval.
- Deterministic, fixed-uncertainty and adaptive-uncertainty controllers use
  identical timestamps, constraints and initial battery energy.
- The MPC uses a 12-step persistent-information horizon, explicit power
  balances, battery efficiency and limits, grid recourse, curtailment and
  unmet-demand penalties, with binary charge/discharge exclusivity.
- Baseline, PV-shift, EV-shift and combined-shift scenarios are executed with
  unchanged forecasts and calibration data.
- Ten automated tests pass. The manuscript builder independently validates
  12 trajectories for battery conservation, power balance and power limits.
- The online adaptive-conformal interval path is implemented and tested: each
  interval is formed before the current observation updates its radius.
- The optimization model now supplies the executed current-step action directly;
  no post-solve manual feasibility clipping is used. Grid recourse remains an
  optimization variable, with balance and limit checks validating the result.
- A real-data path is implemented through ACN-Data, with explicit provenance and
  a documented simulated-demand fallback. A separate one-session Caltech case
  study is now saved under `results/acn_case_study/`; it does not overwrite or
  mix with the main synthetic-EV experiment.
- Five full repeated-seed experiments and cluster-aware paired bootstrap
  confidence intervals have now been executed. The outputs are under
  `results/statistical_replicates/` and `results/statistical_evidence_*.csv`.
  They provide limited repeated-pilot evidence, not a substitute for broader
  periods and sensitivity analysis.

## What the current run demonstrates

The selected continuous processed block contains 3,753 observations (3,002
training and 751 test). The run uses 288 calibration observations and 463
operational observations per scenario/strategy. Under the current assumptions,
unmet demand is zero and strategy differences are small but measurable; adaptive
uncertainty does not consistently outperform fixed uncertainty. This is a
transparent aligned pilot, not proof of adaptive operational superiority.

The main EV series remains simulated because no measured ACN sessions overlap
the February PV evaluation block. A separate Caltech session demonstrates the
measured-demand ingestion path, but its one-session scope is not representative
of fleet-level behavior. The PV channel's original scale and cleaning semantics
are also not independently verified. These limitations must remain in any
paper, presentation or repository summary.

## Remaining work before publication

1. Verify channel `ac_power_metered_kw__4197` against PVDAQ documentation and
   raw-file semantics.
2. Rebuild the processed PV series under one documented, auditable cleaning
   and unit-conversion policy.
3. Expand the separate ACN case study to multiple continuous periods if a
   measured-EV robustness analysis is needed; do not replace the synthetic
   primary experiment without documenting the changed PV season and dates.
4. Evaluate multiple continuous periods and parameter sensitivities; the
   current repeated evidence varies the simulation/model seed on one PV block.
5. Verify that the seed-42 primary outputs and five-seed evidence are the
   artifacts used in the manuscript.
6. Re-run the manuscript alignment script and revise conclusions only after
   those checks.

## Reproduction commands

```bash
.venv/bin/python scripts/run_aligned_experiment.py --rebuild
.venv/bin/python -m pytest -q
.venv/bin/python scripts/align_paper.py
```

The generated aligned manuscript is a review copy. The supplied source DOCX is
left unchanged.
