"""Run repeated aligned experiments and assemble paired results.

This is intentionally opt-in because one full four-scenario replicate solves
1,389 small optimization problems and can take several minutes locally.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_aligned_experiment import main as run_one


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", nargs="+", type=int, default=[42, 43, 44, 45, 46])
    parser.add_argument("--output-root", type=Path, default=ROOT / "results" / "statistical_replicates")
    parser.add_argument("--ev-sessions", type=Path)
    parser.add_argument("--max-rows", type=int, help="Short smoke-run limit; not suitable for study results")
    args = parser.parse_args()
    frames = []
    for seed in args.seeds:
        destination = args.output_root / f"seed_{seed}"
        forecast_workspace = destination / "forecast_workspace"
        run_one(rebuild=True, ev_sessions=args.ev_sessions, seed=seed, max_rows=args.max_rows, output_dir_override=destination, forecast_root_override=forecast_workspace)
        summary = pd.read_csv(destination / "all_scenarios_summary.csv")
        summary["replicate"] = f"seed_{seed}"
        summary["block"] = summary["scenario"]
        frames.append(summary)
    combined = pd.concat(frames, ignore_index=True)
    args.output_root.mkdir(parents=True, exist_ok=True)
    combined.to_csv(args.output_root / "combined_results.csv", index=False)
    print(f"Saved {len(combined)} repeated experiment rows to {args.output_root / 'combined_results.csv'}")


if __name__ == "__main__":
    main()
