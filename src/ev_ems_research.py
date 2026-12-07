"""Reproducible, leakage-safe EMS experiments for the EV project.

The notebook remains useful for exploration, but the research comparison is
implemented here so that every strategy uses the same data, constraints, and
evaluation procedure.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path
from typing import Iterable

import cvxpy as cp
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


@dataclass(frozen=True)
class EMSConfig:
    """Explicit experiment assumptions; change these only with a paper revision."""

    timestep_hours: float = 5.0 / 60.0
    horizon_steps: int = 12
    battery_capacity_kwh: float = 100.0
    battery_min_soc: float = 0.10
    battery_max_soc: float = 0.90
    initial_soc: float = 0.50
    terminal_soc: float = 0.50
    max_charge_kw: float = 30.0
    max_discharge_kw: float = 30.0
    charge_efficiency: float = 0.95
    discharge_efficiency: float = 0.95
    grid_limit_kw: float = 100.0
    grid_cost_per_kwh: float = 0.15
    unmet_penalty_per_kwh: float = 100.0
    curtailment_penalty_per_kwh: float = 0.01
    throughput_penalty_per_kwh: float = 0.001
    terminal_penalty_per_kwh: float = 10.0
    fixed_calibration_window: int = 288

    @property
    def min_energy_kwh(self) -> float:
        return self.battery_capacity_kwh * self.battery_min_soc

    @property
    def max_energy_kwh(self) -> float:
        return self.battery_capacity_kwh * self.battery_max_soc

    @property
    def initial_energy_kwh(self) -> float:
        return self.battery_capacity_kwh * self.initial_soc

    @property
    def terminal_energy_kwh(self) -> float:
        return self.battery_capacity_kwh * self.terminal_soc


def normalize_pv_measurements(
    frame: pd.DataFrame,
    raw_column: str = "ac_power_metered_kw_4197",
    scale_to_kw: float = 1.0,
    capacity_kw: float = 51.84,
) -> tuple[pd.DataFrame, dict]:
    """Apply one auditable PV-channel policy.

    Channel 4197 is selected explicitly because the project data labels it as
    metered kW. No automatic column-dependent scaling is performed. Negative
    readings are treated as invalid, and values above the metadata capacity are
    retained in the audit but excluded from the cleaned signal.
    """

    if raw_column not in frame:
        raise KeyError(f"PV column not found: {raw_column}")
    result = frame.copy()
    raw = pd.to_numeric(result[raw_column], errors="coerce") * scale_to_kw
    invalid_negative = raw < 0
    invalid_capacity = raw > capacity_kw
    result["pv_power_kw"] = raw.mask(invalid_negative | invalid_capacity)
    result["pv_power_kw"] = result["pv_power_kw"].clip(lower=0)
    report = {
        "channel": raw_column,
        "declared_unit": "kW",
        "scale_to_kw": scale_to_kw,
        "capacity_kw": capacity_kw,
        "negative_count": int(invalid_negative.sum()),
        "above_capacity_count": int(invalid_capacity.sum()),
        "missing_after_qc": int(result["pv_power_kw"].isna().sum()),
    }
    return result, report


def rolling_conformal_bounds(
    actual: Iterable[float],
    predicted: Iterable[float],
    *,
    alpha: float = 0.10,
    calibration_window: int = 288,
    min_calibration: int = 48,
    nonnegative: bool = True,
) -> pd.DataFrame:
    """Create one-step-ahead bounds using past errors only.

    At index *t*, the quantile is calculated from errors with index strictly
    less than *t*. This prevents the evaluation observation from influencing its
    own interval. The first observations have unavailable bounds by design.
    """

    y = np.asarray(list(actual), dtype=float)
    pred = np.asarray(list(predicted), dtype=float)
    if y.shape != pred.shape:
        raise ValueError("actual and predicted must have equal length")
    if not 0 < alpha < 1:
        raise ValueError("alpha must be between 0 and 1")
    lower = np.full(len(y), np.nan)
    upper = np.full(len(y), np.nan)
    quantile = np.full(len(y), np.nan)
    for t in range(len(y)):
        start = max(0, t - calibration_window)
        past = np.abs(y[start:t] - pred[start:t])
        past = past[np.isfinite(past)]
        if len(past) < min_calibration:
            continue
        rank = min(len(past), int(np.ceil((len(past) + 1) * (1 - alpha))))
        q = float(np.sort(past)[rank - 1])
        quantile[t] = q
        lower[t] = pred[t] - q
        upper[t] = pred[t] + q
    if nonnegative:
        lower = np.maximum(lower, 0)
        upper = np.maximum(upper, 0)
    return pd.DataFrame({"lower": lower, "upper": upper, "width": upper - lower, "quantile": quantile})


def add_leakage_safe_intervals(
    frame: pd.DataFrame,
    *,
    actual_col: str,
    prediction_col: str,
    prefix: str,
    alpha: float = 0.10,
    calibration_window: int = 288,
    min_calibration: int = 48,
) -> pd.DataFrame:
    """Add rolling conformal intervals without changing row order."""

    intervals = rolling_conformal_bounds(
        frame[actual_col], frame[prediction_col], alpha=alpha,
        calibration_window=calibration_window, min_calibration=min_calibration,
    )
    result = frame.reset_index(drop=True).copy()
    result[f"lower_bound_{prefix}"] = intervals["lower"]
    result[f"upper_bound_{prefix}"] = intervals["upper"]
    result[f"uncertainty_width_{prefix}"] = intervals["width"]
    result[f"interval_available_{prefix}"] = intervals["width"].notna()
    return result


def adaptive_conformal_bounds(
    actual: Iterable[float],
    predicted: Iterable[float],
    *,
    alpha: float = 0.10,
    calibration_window: int = 288,
    step_size: float = 0.25,
    nonnegative: bool = True,
) -> pd.DataFrame:
    """Construct online ACI-style intervals using past miss feedback only.

    The initial radius is calibrated from a disjoint history block.  After an
    interval is scored, its miss indicator updates the radius for the next
    observation.  A miss increases the radius and a covered observation
    decreases it.  This is the adaptive conformal update used for the EMS
    experiment; it is deliberately separate from the rolling empirical
    quantile baseline.
    """

    y = np.asarray(list(actual), dtype=float)
    pred = np.asarray(list(predicted), dtype=float)
    if y.shape != pred.shape:
        raise ValueError("actual and predicted must have equal length")
    if not 0 < alpha < 1:
        raise ValueError("alpha must be between 0 and 1")
    if calibration_window < 1 or len(y) <= calibration_window:
        raise ValueError("a calibration block and an evaluation block are required")
    if step_size <= 0:
        raise ValueError("step_size must be positive")
    errors = np.abs(y - pred)
    finite_calibration = errors[:calibration_window][np.isfinite(errors[:calibration_window])]
    if not len(finite_calibration):
        raise ValueError("calibration block contains no finite residuals")
    rank = min(len(finite_calibration), int(np.ceil((len(finite_calibration) + 1) * (1 - alpha))))
    radius = float(np.sort(finite_calibration)[rank - 1])
    lower = np.full(len(y), np.nan)
    upper = np.full(len(y), np.nan)
    radii = np.full(len(y), np.nan)
    covered = np.full(len(y), np.nan)
    for t in range(calibration_window, len(y)):
        radii[t] = radius
        lower[t] = pred[t] - radius
        upper[t] = pred[t] + radius
        if nonnegative:
            lower[t] = max(0.0, lower[t])
            upper[t] = max(0.0, upper[t])
        if np.isfinite(y[t]):
            covered[t] = float(lower[t] <= y[t] <= upper[t])
            miss = 1.0 - covered[t]
            radius = max(0.0, radius + step_size * (miss - alpha))
    return pd.DataFrame({
        "lower": lower,
        "upper": upper,
        "width": upper - lower,
        "radius": radii,
        "covered": covered,
    })


def add_adaptive_conformal_intervals(
    frame: pd.DataFrame,
    *,
    actual_col: str,
    prediction_col: str,
    prefix: str,
    alpha: float = 0.10,
    calibration_window: int = 288,
    step_size: float = 0.25,
) -> pd.DataFrame:
    """Add online adaptive-conformal bounds without reordering observations."""

    intervals = adaptive_conformal_bounds(
        frame[actual_col], frame[prediction_col], alpha=alpha,
        calibration_window=calibration_window, step_size=step_size,
    )
    result = frame.reset_index(drop=True).copy()
    result[f"lower_bound_{prefix}"] = intervals["lower"]
    result[f"upper_bound_{prefix}"] = intervals["upper"]
    result[f"uncertainty_width_{prefix}"] = intervals["width"]
    result[f"interval_available_{prefix}"] = intervals["width"].notna()
    result[f"conformal_radius_{prefix}"] = intervals["radius"]
    return result


class _DispatchTemplate:
    """Reusable CVXPY model for one horizon length and terminal mode."""

    def __init__(self, n: int, config: EMSConfig, terminal_constraint: bool) -> None:
        dt = config.timestep_hours
        self.pv_forecast = cp.Parameter(n, nonneg=True)
        self.ev_forecast = cp.Parameter(n, nonneg=True)
        self.initial_energy = cp.Parameter()
        self.energy = cp.Variable(n + 1)
        pv_to_ev = cp.Variable(n, nonneg=True)
        charge = cp.Variable(n, nonneg=True)
        discharge = cp.Variable(n, nonneg=True)
        battery_charging = cp.Variable(n, boolean=True)
        grid = cp.Variable(n, nonneg=True)
        unmet = cp.Variable(n, nonneg=True)
        curtailed = cp.Variable(n, nonneg=True)
        constraints = [self.energy[0] == self.initial_energy]
        constraints += [self.energy >= config.min_energy_kwh, self.energy <= config.max_energy_kwh]
        constraints += [charge <= config.max_charge_kw, discharge <= config.max_discharge_kw]
        constraints += [charge <= config.max_charge_kw * battery_charging]
        constraints += [discharge <= config.max_discharge_kw * (1 - battery_charging)]
        constraints += [grid <= config.grid_limit_kw]
        constraints += [pv_to_ev + charge + curtailed == self.pv_forecast]
        constraints += [pv_to_ev + discharge + grid + unmet == self.ev_forecast]
        constraints += [self.energy[1:] == self.energy[:-1] + config.charge_efficiency * charge * dt - discharge * dt / config.discharge_efficiency]
        if terminal_constraint:
            constraints += [self.energy[-1] == config.terminal_energy_kwh]
        terminal_error = cp.abs(self.energy[-1] - config.terminal_energy_kwh)
        objective = cp.Minimize(
            config.grid_cost_per_kwh * cp.sum(grid) * dt
            + config.unmet_penalty_per_kwh * cp.sum(unmet) * dt
            + config.curtailment_penalty_per_kwh * cp.sum(curtailed) * dt
            + config.throughput_penalty_per_kwh * cp.sum(charge + discharge) * dt
            + config.terminal_penalty_per_kwh * terminal_error
        )
        self.problem = cp.Problem(objective, constraints)
        self.actions = (pv_to_ev, charge, discharge, grid, unmet, curtailed)

    def solve(self, pv_forecast: np.ndarray, ev_forecast: np.ndarray, initial_energy: float) -> dict[str, float]:
        self.pv_forecast.value = np.maximum(pv_forecast, 0)
        self.ev_forecast.value = np.maximum(ev_forecast, 0)
        self.initial_energy.value = initial_energy
        try:
            self.problem.solve(solver="HIGHS", warm_start=True)
        except Exception:
            self.problem.solve(solver="SCIPY", warm_start=True)
        if self.problem.status not in {cp.OPTIMAL, cp.OPTIMAL_INACCURATE}:
            raise RuntimeError(f"EMS optimization failed: {self.problem.status}")
        values = [max(0.0, float(variable.value[0])) for variable in self.actions]
        return dict(zip(
            ("pv_to_ev_kw", "battery_charge_kw", "battery_to_ev_kw", "grid_to_ev_kw", "unmet_ev_demand_kw", "curtailed_pv_kw"),
            values,
        ))


@lru_cache(maxsize=8)
def _dispatch_template(n: int, config: EMSConfig, terminal_constraint: bool) -> _DispatchTemplate:
    return _DispatchTemplate(n, config, terminal_constraint)


def _solve_dispatch(
    pv_forecast: np.ndarray,
    ev_forecast: np.ndarray,
    initial_energy: float,
    config: EMSConfig,
    *,
    terminal_constraint: bool,
) -> dict[str, float]:
    """Solve the finite-horizon linear EMS problem and return the first action."""

    n = len(pv_forecast)
    if n == 0:
        raise ValueError("Cannot solve an empty EMS horizon")
    return _dispatch_template(n, config, terminal_constraint).solve(
        pv_forecast, ev_forecast, initial_energy
    )


def simulate_mpc(data: pd.DataFrame, strategy: str, config: EMSConfig = EMSConfig()) -> pd.DataFrame:
    """Run receding-horizon EMS control against actual observations."""

    required = {"timestamp", "actual_pv_kw", "actual_ev_kw", "predicted_pv_kw", "predicted_ev_kw"}
    missing = required - set(data.columns)
    if missing:
        raise KeyError(f"Missing EMS columns: {sorted(missing)}")
    frame = data.sort_values("timestamp").reset_index(drop=True).copy()
    if strategy == "Adaptive Uncertainty" and not {"lower_bound_pv", "upper_bound_pv", "lower_bound_ev", "upper_bound_ev"} <= set(frame.columns):
        raise KeyError("Adaptive Uncertainty requires leakage-safe PV and EV bounds")
    if strategy not in {"Deterministic", "Fixed Uncertainty", "Adaptive Uncertainty"}:
        raise ValueError(f"Unknown strategy: {strategy}")
    if len(frame) <= config.fixed_calibration_window:
        raise ValueError("Input must contain calibration history plus evaluation observations")
    delta = frame["timestamp"].diff().dropna()
    if not (delta == pd.Timedelta(hours=config.timestep_hours)).all():
        raise ValueError("EMS input must be a continuous, regular time series")
    calibration = frame.iloc[:config.fixed_calibration_window]
    fixed = {}
    for prefix in ("pv", "ev"):
        errors = np.abs(calibration[f"actual_{prefix}_kw"] - calibration[f"predicted_{prefix}_kw"])
        rank = min(len(errors), int(np.ceil((len(errors) + 1) * 0.90)))
        fixed[prefix] = float(np.sort(errors)[rank - 1])
    energy = config.initial_energy_kwh
    records = []
    for t in range(config.fixed_calibration_window, len(frame)):
        row = frame.iloc[t]
        end = min(len(frame), t + config.horizon_steps)
        # The current measurements are known and are therefore the first
        # optimization interval. Future values use the information available
        # at issue time; this makes the first action feasible by construction.
        actual_pv = max(0.0, float(row["actual_pv_kw"]))
        actual_ev = max(0.0, float(row["actual_ev_kw"]))
        pv = max(0.0, float(row["predicted_pv_kw"]))
        ev = max(0.0, float(row["predicted_ev_kw"]))
        pv_margin = ev_margin = 0.0
        if strategy == "Fixed Uncertainty":
            pv_margin, ev_margin = fixed["pv"], fixed["ev"]
            pv, ev = max(0.0, pv - fixed["pv"]), ev + fixed["ev"]
        elif strategy == "Adaptive Uncertainty":
            pv_margin = float(row["upper_bound_pv"] - row["predicted_pv_kw"])
            ev_margin = float(row["upper_bound_ev"] - row["predicted_ev_kw"])
            pv, ev = float(row["lower_bound_pv"]), float(row["upper_bound_ev"])
        horizon_pv = np.full(end - t, pv)
        horizon_ev = np.full(end - t, ev)
        horizon_pv[0] = actual_pv
        horizon_ev[0] = actual_ev
        action = _solve_dispatch(
            horizon_pv, horizon_ev, energy, config,
            terminal_constraint=False,
        )
        # The first optimization action is already feasible for the measured
        # current interval; execute it directly without manual clipping.
        pv_to_ev = action["pv_to_ev_kw"]
        charge = action["battery_charge_kw"]
        discharge = action["battery_to_ev_kw"]
        grid = action["grid_to_ev_kw"]
        unmet = action["unmet_ev_demand_kw"]
        curtailed = action["curtailed_pv_kw"]
        energy = energy + config.charge_efficiency * charge * config.timestep_hours - discharge * config.timestep_hours / config.discharge_efficiency
        if not config.min_energy_kwh - 1e-7 <= energy <= config.max_energy_kwh + 1e-7:
            raise RuntimeError("Realized battery energy violates physical bounds")
        records.append({
            "timestamp": row["timestamp"], "strategy": strategy,
            "regime": row.get("regime", "baseline"),
            "pv_generation_kw": actual_pv, "ev_demand_kw": actual_ev,
            "predicted_pv_kw": row["predicted_pv_kw"], "predicted_ev_kw": row["predicted_ev_kw"],
            "lower_bound_pv": max(0.0, row["predicted_pv_kw"] - pv_margin),
            "upper_bound_pv": row["predicted_pv_kw"] + pv_margin,
            "lower_bound_ev": max(0.0, row["predicted_ev_kw"] - ev_margin),
            "upper_bound_ev": row["predicted_ev_kw"] + ev_margin,
            "pv_to_ev_kw": pv_to_ev, "battery_charge_kw": charge,
            "battery_to_ev_kw": discharge, "grid_to_ev_kw": grid,
            "unmet_ev_demand_kw": unmet, "curtailed_pv_kw": curtailed,
            "battery_energy_kwh": energy, "battery_soc": energy / config.battery_capacity_kwh,
            "grid_energy_kwh": grid * config.timestep_hours,
            "grid_cost": grid * config.timestep_hours * config.grid_cost_per_kwh,
            "pv_energy_generated_kwh": actual_pv * config.timestep_hours,
            "pv_used_kwh": (pv_to_ev + charge) * config.timestep_hours,
            "surplus_pv_energy_kwh": curtailed * config.timestep_hours,
            "pv_balance_error_kw": actual_pv - pv_to_ev - charge - curtailed,
            "ev_balance_error_kw": actual_ev - pv_to_ev - discharge - grid - unmet,
        })
    return pd.DataFrame(records)


def evaluate_strategies(results: dict[str, pd.DataFrame], config: EMSConfig = EMSConfig()) -> pd.DataFrame:
    """Produce comparable operational metrics, including terminal-SoC checks."""

    rows = []
    for strategy, frame in results.items():
        rows.append({
            "strategy": strategy,
            "observations": len(frame),
            "grid_energy_kwh": frame["grid_energy_kwh"].sum(),
            "grid_cost": frame["grid_cost"].sum(),
            "pv_energy_generated_kwh": frame["pv_energy_generated_kwh"].sum(),
            "pv_used_kwh": frame["pv_used_kwh"].sum(),
            "pv_utilisation_pct": 100.0 * frame["pv_used_kwh"].sum() / max(frame["pv_energy_generated_kwh"].sum(), 1e-12),
            "surplus_pv_energy_kwh": frame["surplus_pv_energy_kwh"].sum(),
            "unmet_ev_energy_kwh": (frame["unmet_ev_demand_kw"] * config.timestep_hours).sum(),
            "curtailed_pv_energy_kwh": (frame["curtailed_pv_kw"] * config.timestep_hours).sum(),
            "battery_throughput_kwh": ((frame["battery_charge_kw"] + frame["battery_to_ev_kw"]) * config.timestep_hours).sum(),
            "initial_soc": config.initial_soc,
            "terminal_soc": frame["battery_soc"].iloc[-1],
            "terminal_soc_error": frame["battery_soc"].iloc[-1] - config.terminal_soc,
            "terminal_energy_deficit_kwh": config.initial_energy_kwh - frame["battery_energy_kwh"].iloc[-1],
            "terminal_adjusted_grid_energy_kwh": frame["grid_energy_kwh"].sum() + (config.initial_energy_kwh - frame["battery_energy_kwh"].iloc[-1]) / config.charge_efficiency,
            "max_grid_kw": frame["grid_to_ev_kw"].max(),
            "max_soc_violation": max(0.0, config.battery_min_soc - frame["battery_soc"].min(), frame["battery_soc"].max() - config.battery_max_soc),
            "max_pv_balance_error_kw": frame["pv_balance_error_kw"].abs().max(),
            "max_ev_balance_error_kw": frame["ev_balance_error_kw"].abs().max(),
            "pv_interval_coverage": ((frame["pv_generation_kw"] >= frame["lower_bound_pv"]) & (frame["pv_generation_kw"] <= frame["upper_bound_pv"])).mean(),
            "ev_interval_coverage": ((frame["ev_demand_kw"] >= frame["lower_bound_ev"]) & (frame["ev_demand_kw"] <= frame["upper_bound_ev"])).mean(),
            "mean_pv_interval_width_kw": (frame["upper_bound_pv"] - frame["lower_bound_pv"]).mean(),
            "mean_ev_interval_width_kw": (frame["upper_bound_ev"] - frame["lower_bound_ev"]).mean(),
        })
    return pd.DataFrame(rows)


def save_experiment(results: dict[str, pd.DataFrame], summary: pd.DataFrame, output_dir: Path, config: EMSConfig) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    for strategy, frame in results.items():
        frame.to_csv(output_dir / f"{strategy.lower().replace(' ', '_')}_mpc_results.csv", index=False)
    summary.to_csv(output_dir / "mpc_operational_summary.csv", index=False)
    pd.Series(asdict(config)).to_json(output_dir / "ems_experiment_config.json", indent=2)
    fig, axes = plt.subplots(2, 1, figsize=(12, 7), sharex=True)
    for strategy, frame in results.items():
        axes[0].plot(frame["timestamp"], frame["grid_to_ev_kw"], label=strategy, linewidth=0.8)
        axes[1].plot(frame["timestamp"], frame["battery_soc"], label=strategy, linewidth=0.8)
    axes[0].set_ylabel("Grid import (kW)")
    axes[1].set_ylabel("Battery SoC")
    axes[1].set_xlabel("Time")
    axes[0].legend()
    fig.tight_layout()
    fig.savefig(output_dir / "mpc_strategy_comparison.png", dpi=160)
    plt.close(fig)
