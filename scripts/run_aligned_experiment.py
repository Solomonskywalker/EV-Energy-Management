"""Run the paper-aligned EMS comparison from a saved integrated forecast file."""

from pathlib import Path
import sys
import argparse
import json
import time
from typing import cast

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.ev_ems_research import EMSConfig, add_adaptive_conformal_intervals, add_leakage_safe_intervals, evaluate_strategies, save_experiment, simulate_mpc


def main(max_rows: int | None = None, rebuild: bool = False, ev_sessions=None, seed: int = 42, output_dir_override: Path | None = None, forecast_root_override: Path | None = None) -> None:
    results_dir = forecast_root_override or (ROOT / "results")
    input_file = results_dir / "ems_integrated_forecasts.csv"
    if rebuild or not input_file.exists():
        from build_integrated_forecasts import main as build_forecasts
        build_forecasts(ev_sessions=ev_sessions, seed=seed, results_dir=results_dir)
    data = pd.read_csv(input_file, parse_dates=["timestamp"])
    output_dir = output_dir_override or (results_dir / ("aligned_mpc_smoke" if max_rows is not None else "aligned_mpc"))
    output_dir.mkdir(parents=True, exist_ok=True)
    config = EMSConfig()
    if max_rows is not None:
        data = cast(pd.DataFrame, data.iloc[:config.fixed_calibration_window + max_rows].copy())
    summaries = []
    for scenario in ("baseline", "pv_shift", "ev_shift", "combined_shift"):
        started = time.monotonic()
        sample = data.copy()
        change = config.fixed_calibration_window + (len(sample) - config.fixed_calibration_window) // 2
        sample["regime"] = "before_change"
        sample.loc[change:, "regime"] = "after_change"
        # Controlled stress tests: forecasts remain unchanged; actuals shift.
        if scenario in ("pv_shift", "combined_shift"):
            sample.loc[change:, "actual_pv_kw"] *= 0.60
        if scenario in ("ev_shift", "combined_shift"):
            sample.loc[change:, "actual_ev_kw"] *= 1.50
        for prefix in ("pv", "ev"):
            sample = add_leakage_safe_intervals(sample, actual_col=f"actual_{prefix}_kw", prediction_col=f"predicted_{prefix}_kw", prefix=prefix)
            sample = add_adaptive_conformal_intervals(sample, actual_col=f"actual_{prefix}_kw", prediction_col=f"predicted_{prefix}_kw", prefix=prefix)
        destination = output_dir / scenario
        destination.mkdir(parents=True, exist_ok=True)
        sample.to_csv(destination / "integrated_forecasts_with_intervals.csv", index=False)
        strategies = {}
        for name in ("Deterministic", "Fixed Uncertainty", "Adaptive Uncertainty"):
            print(f"{scenario}: {name} ({len(sample) - config.fixed_calibration_window} steps)", flush=True)
            strategies[name] = simulate_mpc(sample, name, config)
        summary = evaluate_strategies(strategies, config)
        save_experiment(strategies, summary, destination, config)
        summary["scenario"] = scenario
        summaries.append(summary)
        periods = []
        for name, frame in strategies.items():
            for regime, subset in frame.groupby("regime"):
                item = evaluate_strategies({name: subset}, config)
                item["regime"] = regime
                periods.append(item)
        pd.concat(periods).to_csv(destination / "regime_summary.csv", index=False)
        print(f"Completed {scenario} in {time.monotonic() - started:.1f}s", flush=True)
    summary = pd.concat(summaries, ignore_index=True)
    summary.to_csv(output_dir / "all_scenarios_summary.csv", index=False)
    forecast_config = results_dir / "colab_reproduction" / "forecast_config.json"
    ev_source = "unknown"
    if forecast_config.exists():
        ev_source = json.loads(forecast_config.read_text()).get("ev_demand", ev_source)
    (output_dir / "protocol.json").write_text(json.dumps({"calibration_rows": config.fixed_calibration_window, "input_rows": len(data), "start": str(data.timestamp.iloc[0]), "end": str(data.timestamp.iloc[-1]), "alpha": 0.10, "rolling_window": 288, "adaptive_conformal_step_size": 0.25, "horizon_forecast": "current point forecast and margin held constant", "pv_shift_factor": 0.60, "ev_shift_factor": 1.50, "ev_source": ev_source, "pv_source": "legacy processed PV; channel units not independently verified", "seed": seed, "study_protocol": "simulation-based primary experiment with simulated EV demand"}, indent=2))
    print(summary.to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the aligned EMS comparison")
    parser.add_argument("--max-rows", type=int, default=None, help="Optional operational-row limit, in addition to calibration history")
    parser.add_argument("--rebuild", action="store_true", help="Rebuild forecasts using the paper's four calendar features")
    parser.add_argument("--ev-sessions", type=Path, help="Downloaded ACN-Data JSON for measured EV demand")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    main(max_rows=args.max_rows, rebuild=args.rebuild, ev_sessions=args.ev_sessions, seed=args.seed, output_dir_override=args.output_dir)
