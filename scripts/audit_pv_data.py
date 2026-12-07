"""Audit PV source files and write a reproducible quality report."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd


def audit_file(path: Path) -> dict:
    frame = pd.read_csv(path)
    timestamp_col = next((c for c in frame.columns if c.lower() in {"timestamp", "time", "datetime"}), None)
    numeric_cols = frame.select_dtypes(include="number").columns.tolist()
    report = {
        "file": str(path),
        "rows": int(len(frame)),
        "columns": frame.columns.tolist(),
        "missing_by_column": frame.isna().sum().astype(int).to_dict(),
        "duplicate_rows": int(frame.duplicated().sum()),
        "duplicate_timestamps": None,
        "timestamp_range": None,
        "timestamp_interval_counts_minutes": None,
        "numeric_summary": {},
    }
    if timestamp_col:
        timestamps = pd.to_datetime(frame[timestamp_col], errors="coerce", utc=True)
        valid = timestamps.dropna().sort_values()
        report["timestamp_range"] = [str(valid.iloc[0]), str(valid.iloc[-1])] if len(valid) else None
        report["duplicate_timestamps"] = int(timestamps.duplicated().sum())
        intervals = valid.diff().dropna().dt.total_seconds().div(60)
        report["timestamp_interval_counts_minutes"] = intervals.value_counts().sort_index().to_dict()
    for column in numeric_cols:
        values = pd.to_numeric(frame[column], errors="coerce")
        report["numeric_summary"][column] = {
            "missing": int(values.isna().sum()),
            "negative": int((values < 0).sum()),
            "zero": int((values == 0).sum()),
            "min": float(values.min()) if values.notna().any() else None,
            "max": float(values.max()) if values.notna().any() else None,
            "mean": float(values.mean()) if values.notna().any() else None,
        }
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, default=Path("results/data_audit/pv_audit_report.json"))
    args = parser.parse_args()
    reports = [audit_file(path) for path in args.paths]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(reports, indent=2, default=str))
    print(f"Audited {len(reports)} files; wrote {args.output}")


if __name__ == "__main__":
    main()
