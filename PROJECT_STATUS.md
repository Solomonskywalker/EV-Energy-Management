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
  unmet-demand penalties.
- Baseline, PV-shift, EV-shift and combined-shift scenarios are executed with
  unchanged forecasts and calibration data.
- Five automated tests pass. The manuscript builder independently validates
  12 trajectories for battery conservation, power balance and power limits.

## What the current run demonstrates

The selected continuous processed block contains 3,753 observations (3,002
training and 751 test). The run uses 288 calibration observations and 463
operational observations per scenario/strategy. Under the current assumptions,
unmet demand is zero and strategy operations are numerically indistinguishable;
battery cycling is negligible. This is a transparent aligned pilot, not proof
of adaptive operational superiority.

The EV series is simulated because the supplied PVDAQ source has no measured EV
charging records. The PV channel's original scale and cleaning semantics are
also not independently verified. These limitations must remain in any paper,
presentation or repository summary.

## Remaining work before publication

1. Verify channel `ac_power_metered_kw__4197` against PVDAQ documentation and
   raw-file semantics.
2. Rebuild the processed PV series under one documented, auditable cleaning
   and unit-conversion policy.
3. Replace or validate the simulated EV profile with measured or independently
   justified demand data.
4. Evaluate multiple continuous periods, seeds and parameter sensitivities;
   report uncertainty in the comparison rather than relying on one short
   block.
5. Re-run the manuscript alignment script and revise conclusions only after
   those checks.

## Reproduction commands

```bash
.venv/bin/python scripts/run_aligned_experiment.py --rebuild
.venv/bin/python -m pytest -q
.venv/bin/python scripts/align_paper.py
```

The generated aligned manuscript is a review copy. The supplied source DOCX is
left unchanged.
