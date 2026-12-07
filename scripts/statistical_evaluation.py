"""Summarize repeated EMS runs with paired block bootstrap intervals."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.statistical_evidence import summarize_paired_results


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("results", type=Path)
    parser.add_argument("--metric", default="grid_energy_kwh")
    parser.add_argument("--output", type=Path, default=Path("results/statistical_evidence.csv"))
    parser.add_argument("--scenario-only", action="store_true", help="Report only scenario-specific rows, excluding the overall aggregate")
    parser.add_argument("--allow-smoke", action="store_true", help="Allow intentionally short smoke results; never use for study evidence")
    args = parser.parse_args()
    frame = pd.read_csv(args.results)
    if not args.allow_smoke:
        if "observations" not in frame or int(frame["observations"].min()) < 463:
            raise ValueError("Refusing short-run results; use full 463-step runs or pass --allow-smoke explicitly")
        if "replicate" not in frame or frame["replicate"].nunique() < 2:
            raise ValueError("At least two replicate seeds are required for statistical evidence")
    result = summarize_paired_results(frame, metric=args.metric, include_overall=not args.scenario_only)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(args.output, index=False)
    print(result.to_string(index=False))


if __name__ == "__main__":
    main()
