"""Create a separate, small measured-EV ACN-Data case study.

This case study intentionally does not overwrite the synthetic-EV experiment
outputs. It aligns a bounded PV window with measured ACN charging-current data,
then writes an auditable five-minute demand series and summary statistics.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from build_integrated_forecasts import real_ev_demand_from_acn

ROOT = Path(__file__).resolve().parents[1]
PV_FILE = ROOT / "dataset" / "processed" / "pv_system_1200_2018_2019_legacy.csv"
OUT = ROOT / "results" / "acn_case_study"


def main(ev_sessions: Path, start: str, end: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    pv = pd.read_csv(PV_FILE, parse_dates=["timestamp"])
    pv["pv_power_kw"] = pd.to_numeric(pv["pv_power_kw"], errors="coerce")
    pv = pv.dropna(subset=["timestamp", "pv_power_kw"])
    window = pv.loc[
        (pv["timestamp"] >= pd.Timestamp(start))
        & (pv["timestamp"] < pd.Timestamp(end) + pd.Timedelta(days=1))
    ].copy()
    raw_rows = len(window)
    window = (
        window.sort_values("timestamp")
        .set_index("timestamp")[["pv_power_kw"]]
        .resample("5min")
        .mean()
    )
    missing_pv_bins = int(window["pv_power_kw"].isna().sum())
    window = window.dropna().reset_index()

    window["actual_ev_kw"] = real_ev_demand_from_acn(ev_sessions, window["timestamp"])
    output = window[["timestamp", "pv_power_kw", "actual_ev_kw"]].rename(
        columns={"pv_power_kw": "pv_power_kw", "actual_ev_kw": "measured_ev_kw"}
    )
    output.to_csv(OUT / "measured_ev_demand.csv", index=False)
    summary = {
        "case": "separate ACN-Data measured-EV case study",
        "site": "caltech",
        "start": str(output["timestamp"].iloc[0]),
        "end": str(output["timestamp"].iloc[-1]),
        "five_minute_rows": int(len(output)),
        "raw_pv_rows_before_resampling": int(raw_rows),
        "missing_pv_bins_dropped": missing_pv_bins,
        "pv_cleaning": "sort, aggregate into five-minute means, drop empty bins",
        "nonzero_ev_intervals": int((output["measured_ev_kw"] > 0).sum()),
        "total_ev_energy_kwh": float(output["measured_ev_kw"].sum() / 12.0),
        "peak_ev_kw": float(output["measured_ev_kw"].max()),
        "mean_ev_kw": float(output["measured_ev_kw"].mean()),
        "ev_source": str(ev_sessions),
        "ev_power_conversion": "chargingCurrent_A * 208 V / 1000",
        "main_synthetic_experiment_unchanged": True,
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ev-sessions", type=Path, required=True)
    parser.add_argument("--start", default="2018-04-25")
    parser.add_argument("--end", default="2018-04-26")
    args = parser.parse_args()
    main(args.ev_sessions, args.start, args.end)
