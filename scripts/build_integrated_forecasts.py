"""Build the reproducible forecast input consumed by the aligned EMS run.

This is the script equivalent of the relevant Colab notebook cells.  EV demand
is deliberately labelled as simulated: PVDAQ contains PV measurements, not
vehicle-level charging records.
"""

from __future__ import annotations

import json
import argparse
from pathlib import Path
import sys

import numpy as np  # type: ignore[import-not-found]
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "dataset" / "processed" / "pv_system_1200_2018_2019_legacy.csv"
RESULTS = ROOT / "results"
OUT = RESULTS / "colab_reproduction"
EVALUATION_OBSERVATIONS = 22_430


def simulated_ev_demand(timestamps: pd.Series, seed: int = 42) -> pd.Series:
    """Create the paper's baseline/peak/weekday/noise EV-demand profile."""
    rng = np.random.default_rng(seed)
    hour = timestamps.dt.hour + timestamps.dt.minute / 60.0
    morning = 18.0 * np.exp(-0.5 * ((hour - 8.0) / 1.8) ** 2)
    evening = 24.0 * np.exp(-0.5 * ((hour - 18.0) / 2.2) ** 2)
    weekday_factor = np.where(timestamps.dt.day_of_week < 5, 1.0, 0.78)
    demand = (6.0 + morning + evening) * weekday_factor
    demand += rng.normal(0.0, 1.2, len(timestamps))
    return pd.Series(np.clip(demand, 0.0, None), index=timestamps.index, name="actual_ev_kw")


def real_ev_demand_from_acn(path: Path, timestamps: pd.Series) -> pd.Series:
    """Aggregate downloaded ACN-Data sessions into five-minute kW demand.

    The downloader writes a ``sessions`` list, while direct ACN-Data API
    responses use the HAL ``_items`` field.  The loader also accepts a plain
    list to make archived downloads easy to reuse.  Sessions without measured
    time series are skipped rather than imputed silently.
    """
    payload = json.loads(path.read_text())
    if isinstance(payload, dict):
        sessions = payload.get("sessions", payload.get("_items", []))
    else:
        sessions = payload
    demand = pd.Series(0.0, index=pd.DatetimeIndex(timestamps), name="actual_ev_kw")
    used = 0
    for session in sessions:
        series = session.get("chargingCurrent") or session.get("pilotSignal")
        if not isinstance(series, dict):
            continue
        values = series.get("current", series.get("pilot"))
        times = series.get("timestamps")
        if not values or not times or len(values) != len(times):
            continue
        ts = pd.to_datetime(times, utc=True).tz_convert(None)
        current = pd.to_numeric(pd.Series(values), errors="coerce").to_numpy()
        valid = np.isfinite(current)
        if not valid.any():
            continue
        # ACN current is converted using the common 208 V three-phase
        # approximation. The conversion is recorded in forecast_config.json.
        power_kw = np.maximum(current, 0.0) * 208.0 / 1000.0
        series_frame = pd.Series(power_kw[valid], index=ts[valid]).resample("5min").mean()
        aligned = series_frame.reindex(demand.index).fillna(0.0)
        demand = demand.add(aligned, fill_value=0.0)
        used += 1
    if not used:
        raise ValueError("ACN file contains no usable measured charging time series")
    return demand.fillna(0.0).reset_index(drop=True)


def add_time_features(frame: pd.DataFrame, value_col: str, target_col: str) -> tuple[pd.DataFrame, list[str]]:
    result = frame.copy()
    ts = result["timestamp"]
    result["hour"] = ts.dt.hour
    result["minute"] = ts.dt.minute
    result["day_of_week"] = ts.dt.day_of_week
    result["month"] = ts.dt.month
    result["day_of_year"] = ts.dt.day_of_year
    # Calendar variables are known before the target interval, as in paper 3.3.
    result[target_col] = result[value_col]
    features = ["hour", "month", "day_of_year", "day_of_week"]
    return result, features


def fit_forecast(frame: pd.DataFrame, value_col: str, prediction_col: str, seed: int = 42) -> tuple[pd.DataFrame, dict]:
    data, features = add_time_features(frame, value_col, "target")
    data = data.dropna(subset=features + ["target"]).reset_index(drop=True)
    split = int(len(data) * 0.80)
    # Two workers keep the full 100-tree Colab configuration reproducible
    # without exhausting memory on smaller development machines.
    model = RandomForestRegressor(n_estimators=100, random_state=seed, n_jobs=2, min_samples_leaf=2)
    model.fit(data.loc[: split - 1, features], data.loc[: split - 1, "target"])
    data[prediction_col] = np.nan
    data.loc[split:, prediction_col] = model.predict(data.loc[split:, features])
    actual = data.loc[split:, "target"]
    predicted = data.loc[split:, prediction_col]
    metrics = {
        "target": value_col,
        "observations": int(len(data)),
        "training_observations": int(split),
        "testing_observations": int(len(data) - split),
        "mae_kw": float(mean_absolute_error(actual, predicted)),
        "rmse_kw": float(mean_squared_error(actual, predicted) ** 0.5),
        "r2": float(r2_score(actual, predicted)),
        "n_estimators": 100,
        "random_state": seed,
        "split_fraction": 0.80,
    }
    return data, metrics


def main(ev_sessions: Path | None = None, seed: int = 42, results_dir: Path | None = None) -> None:
    results_root = results_dir or RESULTS
    forecast_out = results_root / "colab_reproduction"
    results_root.mkdir(parents=True, exist_ok=True)
    forecast_out.mkdir(parents=True, exist_ok=True)
    if not PROCESSED.exists():
        raise FileNotFoundError(f"Missing processed PV input: {PROCESSED}")
    pv = pd.read_csv(PROCESSED, parse_dates=["timestamp"])
    pv = pv[["timestamp", "pv_power_kw"]].dropna().sort_values("timestamp").drop_duplicates("timestamp")
    pv["pv_power_kw"] = pd.to_numeric(pv["pv_power_kw"], errors="coerce")
    pv.loc[~pv["pv_power_kw"].between(0, 51.84), "pv_power_kw"] = np.nan
    pv = pv.dropna().reset_index(drop=True)
    # Select a genuinely continuous block; row shifts must not bridge gaps.
    groups = pv.timestamp.diff().ne(pd.Timedelta(minutes=5)).cumsum()
    longest = groups.value_counts().idxmax()
    pv = pv.loc[groups == longest].reset_index(drop=True)
    # Match the finite continuous evaluation block used by the existing
    # aligned experiment while keeping the notebook-derived forecast build
    # fast and reproducible on a development machine.
    if len(pv) > EVALUATION_OBSERVATIONS:
        pv = pv.iloc[:EVALUATION_OBSERVATIONS].reset_index(drop=True)
    if ev_sessions is None:
        pv["actual_ev_kw"] = simulated_ev_demand(pv["timestamp"], seed=seed)
        ev_source = "simulated"
        ev_conversion = None
    else:
        pv["actual_ev_kw"] = real_ev_demand_from_acn(ev_sessions, pv["timestamp"])
        ev_source = "ACN-Data measured charging-current time series"
        ev_conversion = "current_A * 208 V / 1000"

    pv_model, pv_metrics = fit_forecast(pv[["timestamp", "pv_power_kw"]], "pv_power_kw", "predicted_pv_kw", seed=seed)
    ev_model, ev_metrics = fit_forecast(pv[["timestamp", "actual_ev_kw"]], "actual_ev_kw", "predicted_ev_kw", seed=seed)
    result = pd.merge(
        pv_model[["timestamp", "target", "predicted_pv_kw"]].rename(columns={"target": "actual_pv_kw"}),
        ev_model[["timestamp", "target", "predicted_ev_kw"]].rename(columns={"target": "actual_ev_kw"}),
        on="timestamp", how="inner",
    ).dropna(subset=["predicted_pv_kw", "predicted_ev_kw"])
    result.to_csv(results_root / "ems_integrated_forecasts.csv", index=False)
    metrics = pd.DataFrame([pv_metrics, ev_metrics])
    metrics.to_csv(forecast_out / "forecast_metrics.csv", index=False)
    (forecast_out / "forecast_config.json").write_text(json.dumps({"source": str(PROCESSED), "ev_demand": ev_source, "ev_sessions_file": str(ev_sessions) if ev_sessions else None, "ev_power_conversion": ev_conversion, "seed": seed, "evaluation_observations": len(pv), "features": ["hour", "month", "day_of_year", "day_of_week"], "start": str(pv.timestamp.iloc[0]), "end": str(pv.timestamp.iloc[-1]), "pv_units_status": "legacy processed kW; independently unverified", "min_samples_leaf": 2}, indent=2))
    result.to_csv(forecast_out / "ems_integrated_forecasts.csv", index=False)
    print(metrics.to_string(index=False))
    print(f"Saved {len(result):,} integrated forecast rows to {results_root / 'ems_integrated_forecasts.csv'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ev-sessions", type=Path, help="Downloaded ACN-Data JSON; omit to use the documented simulation")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    main(ev_sessions=args.ev_sessions, seed=args.seed)
