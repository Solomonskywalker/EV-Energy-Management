# Paper-ready results summary

## Study description

This study evaluates an uncertainty-aware energy-management controller for a
PV-powered EV charging system. The primary experiment uses 3,753 continuous
five-minute observations, with 3,002 observations for chronological model
training and 751 for testing. Each scenario/strategy combination contains 288
calibration observations and 463 operational observations. The controller uses
a 12-step, one-hour receding-horizon mixed-integer model.

PV generation is taken from the supplied PVDAQ-derived series. EV charging
demand is simulated and must not be described as measured demand. Four
scenarios are evaluated: baseline, reduced PV generation (PV × 0.60), increased
EV demand (EV × 1.50), and the combined shift. Forecasts and calibration data
are held fixed across the shifted scenarios.

## Main operational results

Table 1 reports the seed-42 primary experiment. Values are aggregated over the
463 operational observations in each scenario. Grid cost is reported in the
study's cost units; PV utilisation is the percentage of generated PV energy
used by the system. Lower grid energy and grid cost are preferable, while
higher PV utilisation is preferable.

**Table 1. Primary operational comparison.**

| Scenario | Strategy | Grid energy (kWh) | Grid cost | PV utilisation (%) | Battery throughput (kWh) | Unmet EV energy (kWh) |
|---|---|---:|---:|---:|---:|---:|
| Baseline | Deterministic | 409.26 | 61.39 | 50.33 | 14.90 | 0.00 |
| Baseline | Fixed uncertainty | 404.10 | 60.61 | 55.59 | 25.42 | 0.00 |
| Baseline | Adaptive uncertainty | 404.78 | 60.72 | 54.92 | 24.79 | 0.00 |
| PV × 0.60 | Deterministic | 411.86 | 61.78 | 50.02 | 14.39 | 0.00 |
| PV × 0.60 | Fixed uncertainty | 406.25 | 60.94 | 55.50 | 25.34 | 0.00 |
| PV × 0.60 | Adaptive uncertainty | 406.86 | 61.03 | 54.79 | 24.79 | 0.00 |
| EV × 1.50 | Deterministic | 521.13 | 78.17 | 51.08 | 14.39 | 0.00 |
| EV × 1.50 | Fixed uncertainty | 515.36 | 77.30 | 56.35 | 25.51 | 0.00 |
| EV × 1.50 | Adaptive uncertainty | 515.86 | 77.38 | 56.09 | 25.49 | 0.00 |
| Combined shift | Deterministic | 523.84 | 78.58 | 50.73 | 14.39 | 0.00 |
| Combined shift | Fixed uncertainty | 518.07 | 77.71 | 56.20 | 25.51 | 0.00 |
| Combined shift | Adaptive uncertainty | 518.72 | 77.81 | 55.62 | 24.92 | 0.00 |

Across all four scenarios, both uncertainty-aware strategies reduced grid
energy and grid cost relative to deterministic control and increased PV
utilisation. Fixed uncertainty was marginally better than adaptive uncertainty
in the primary run: the adaptive controller used 0.61–0.82 kWh more grid
energy and incurred 0.10–0.13 higher cost, depending on the scenario. Neither
strategy produced unmet EV demand.

## Repeated-seed evidence

Five independent seeds (42–46) were evaluated using paired,
replicate-clustered bootstrap intervals. The values below are adaptive
uncertainty minus the comparison strategy; therefore, negative values favour
adaptive uncertainty for grid energy and grid cost, while positive values
favour it for PV utilisation.

**Table 2. Overall repeated-seed differences.**

| Metric | Comparison | Mean difference | 95% bootstrap interval | Interpretation |
|---|---|---:|---:|---|
| Grid energy (kWh) | Deterministic | −4.22 | [−4.80, −3.61] | Lower with adaptive uncertainty |
| Grid energy (kWh) | Fixed uncertainty | +0.42 | [+0.20, +0.63] | Slightly higher with adaptive uncertainty |
| Grid cost | Deterministic | −0.63 | [−0.72, −0.54] | Lower with adaptive uncertainty |
| Grid cost | Fixed uncertainty | +0.06 | [+0.03, +0.09] | Slightly higher with adaptive uncertainty |
| PV utilisation (percentage points) | Deterministic | +4.26 | [+3.73, +4.76] | Higher with adaptive uncertainty |
| PV utilisation (percentage points) | Fixed uncertainty | −0.33 | [−0.50, −0.11] | Slightly lower with adaptive uncertainty |

These intervals provide repeated-pilot evidence only. Five seed clusters from
one continuous PV block are not sufficient to establish generalisation across
seasons, sites, PV-unit interpretations, or EV-demand populations.

## Interpretation for the manuscript

The results support the narrower claim that incorporating forecast uncertainty
into the MPC improves renewable utilisation and reduces grid dependence
relative to deterministic control under the tested conditions. They do not
support the stronger claim that adaptive uncertainty is consistently superior
to a fixed uncertainty interval. In this experiment, fixed uncertainty
performed slightly better on grid energy, grid cost, and PV utilisation in the
overall repeated-seed comparison.

All saved trajectories passed power-balance, battery-conservation, and
operational-limit checks. The absence of unmet demand should therefore be
reported as a result of this configured experiment, not as evidence that the
method will eliminate unmet demand in other operating regimes.

## Limitations that should remain in the paper

1. EV demand in the primary experiment is simulated because the supplied PV
   source does not contain measured EV charging records.
2. The PV series is a legacy processed channel. Its physical scale and
   historical cleaning semantics require independent verification against
   PVDAQ documentation.
3. The repeated analysis varies the model/simulation seed on one continuous PV
   block; it does not replace multi-period, multi-season, or sensitivity
   analysis.
4. The separate ACN-Data case study demonstrates measured charging demand from
   one Caltech session and must not be combined with the primary synthetic-EV
   experiment or presented as fleet-level validation.

## Reproducibility

The primary experiment can be rebuilt with:

```bash
.venv/bin/python scripts/run_aligned_experiment.py --rebuild --seed 42
.venv/bin/python scripts/align_paper.py
```

The underlying machine-readable results are in
`results/aligned_mpc/all_scenarios_summary.csv`, and the repeated-seed evidence
is in `results/statistical_evidence_*.csv`.
