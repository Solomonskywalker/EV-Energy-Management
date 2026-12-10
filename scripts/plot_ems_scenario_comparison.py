"""Create the publication comparison of the final scenario-specific EMS runs.

The inputs are the saved trajectories from the paper-aligned mixed-integer
experiment in ``results/aligned_mpc``.  This script deliberately does not
rerun the EMS or alter any experimental result.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.ticker import FormatStrFormatter, MaxNLocator
import pandas as pd
from matplotlib.lines import Line2D


ROOT = Path(__file__).resolve().parents[1]
INPUT_ROOT = ROOT / "results" / "aligned_mpc"
OUTPUT_DIR = ROOT / "results"

SCENARIOS = (
    ("baseline", "Baseline"),
    ("pv_shift", "PV Shift"),
    ("ev_shift", "EV Demand Shift"),
    ("combined_shift", "Combined Shift"),
)
STRATEGIES = (
    "Deterministic",
    "Fixed Uncertainty",
    "Adaptive Uncertainty",
)
FILES = {
    "Deterministic": "deterministic_mpc_results.csv",
    "Fixed Uncertainty": "fixed_uncertainty_mpc_results.csv",
    "Adaptive Uncertainty": "adaptive_uncertainty_mpc_results.csv",
}
COLORS = {
    # Okabe-Ito-inspired colours with good separation in print and for
    # common forms of colour-vision deficiency.
    "Deterministic": "#0072B2",
    "Fixed Uncertainty": "#D55E00",
    "Adaptive Uncertainty": "#009E73",
}
LINESTYLES = {
    "Deterministic": "-",
    "Fixed Uncertainty": "--",
    "Adaptive Uncertainty": ":",
}
EXPECTED_COLUMNS = {"timestamp", "strategy", "grid_to_ev_kw", "battery_soc"}


def load_and_validate() -> tuple[dict[str, dict[str, pd.DataFrame]], dict[str, int]]:
    """Load every final trajectory and validate its temporal alignment."""

    data: dict[str, dict[str, pd.DataFrame]] = {}
    observations: dict[str, int] = {}
    for scenario, _ in SCENARIOS:
        scenario_dir = INPUT_ROOT / scenario
        data[scenario] = {}
        timestamp_sets: dict[str, pd.DatetimeIndex] = {}
        for strategy in STRATEGIES:
            path = scenario_dir / FILES[strategy]
            if not path.exists():
                raise FileNotFoundError(f"Missing final result file: {path}")
            frame = pd.read_csv(path, parse_dates=["timestamp"])
            missing = EXPECTED_COLUMNS - set(frame.columns)
            if missing:
                raise ValueError(f"{path} is missing required columns: {sorted(missing)}")
            if frame["timestamp"].isna().any():
                raise ValueError(f"{path} contains missing timestamps")
            if not frame["timestamp"].is_monotonic_increasing:
                raise ValueError(f"{path} timestamps are not ordered")
            if frame["timestamp"].duplicated().any():
                raise ValueError(f"{path} contains duplicated timestamps")
            if frame[["grid_to_ev_kw", "battery_soc"]].isna().any().any():
                raise ValueError(f"{path} contains missing plotted values")
            if set(frame["strategy"].unique()) != {strategy}:
                raise ValueError(f"{path} has an unexpected strategy label")
            if not frame["battery_soc"].between(0.0, 1.0).all():
                raise ValueError(f"{path} has SoC values outside the stored fraction range [0, 1]")
            timestamp_sets[strategy] = pd.DatetimeIndex(frame["timestamp"])
            data[scenario][strategy] = frame

        reference = timestamp_sets[STRATEGIES[0]]
        if any(not timestamps.equals(reference) for timestamps in timestamp_sets.values()):
            raise ValueError(f"{scenario}: strategies do not share identical evaluation timestamps")
        observations[scenario] = len(reference)

    return data, observations


def make_figure(data: dict[str, dict[str, pd.DataFrame]]) -> plt.Figure:
    """Build and return the eight-panel comparison figure."""

    all_grid = pd.concat(
        [data[scenario][strategy]["grid_to_ev_kw"] for scenario, _ in SCENARIOS for strategy in STRATEGIES]
    )
    all_soc_pct = pd.concat(
        [100.0 * data[scenario][strategy]["battery_soc"] for scenario, _ in SCENARIOS for strategy in STRATEGIES]
    )
    grid_upper = max(1.0, float(all_grid.max()) * 1.05)
    soc_lower, soc_upper = 45.0, 65.0
    if float(all_soc_pct.min()) < soc_lower or float(all_soc_pct.max()) > soc_upper:
        raise ValueError(
            "Observed SoC values do not fit the requested common 45–65% axis: "
            f"{all_soc_pct.min():.3f}% to {all_soc_pct.max():.3f}%"
        )
    elapsed_max = max(
        float((data[scenario][STRATEGIES[0]]["timestamp"] - data[scenario][STRATEGIES[0]]["timestamp"].iloc[0]).dt.total_seconds().max() / 3600.0)
        for scenario, _ in SCENARIOS
    )

    plt.rcParams.update(
        {
            "font.family": "serif",
            "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
            "font.size": 11,
            "axes.titlesize": 13,
            "axes.labelsize": 11,
            "xtick.labelsize": 10,
            "ytick.labelsize": 10,
            "legend.fontsize": 11,
            "axes.linewidth": 0.8,
        }
    )
    figure, axes = plt.subplots(4, 2, figsize=(12, 13.5), sharex="col", constrained_layout=False)
    panel_letters = iter("abcdefgh")

    for row, (scenario, title) in enumerate(SCENARIOS):
        grid_axis, soc_axis = axes[row]
        for strategy in STRATEGIES:
            frame = data[scenario][strategy]
            elapsed_hours = (
                frame["timestamp"] - frame["timestamp"].iloc[0]
            ).dt.total_seconds() / 3600.0
            grid_axis.plot(
                elapsed_hours, frame["grid_to_ev_kw"],
                color=COLORS[strategy], linestyle=LINESTYLES[strategy], linewidth=1.45,
                solid_capstyle="round", dash_capstyle="round",
            )
            soc_axis.plot(
                elapsed_hours, 100.0 * frame["battery_soc"],
                color=COLORS[strategy], linestyle=LINESTYLES[strategy], linewidth=1.45,
                solid_capstyle="round", dash_capstyle="round",
            )

        grid_axis.set_title(f"({next(panel_letters)}) {title} – Grid Import", pad=7)
        soc_axis.set_title(f"({next(panel_letters)}) {title} – Battery SoC", pad=7)
        grid_axis.set_ylabel("Grid electricity import (kW)")
        soc_axis.set_ylabel("Battery state of charge (%)")
        grid_axis.set_xlabel("Elapsed operational time (h)")
        soc_axis.set_xlabel("Elapsed operational time (h)")
        grid_axis.grid(True, color="#b8c2cc", linewidth=0.55, alpha=0.55)
        soc_axis.grid(True, color="#b8c2cc", linewidth=0.55, alpha=0.55)
        grid_axis.set_axisbelow(True)
        soc_axis.set_axisbelow(True)
        grid_axis.set_xlim(0, elapsed_max)
        soc_axis.set_xlim(0, elapsed_max)
        grid_axis.set_ylim(0, grid_upper)
        soc_axis.set_ylim(soc_lower, soc_upper)
        grid_axis.xaxis.set_major_locator(MaxNLocator(nbins=5))
        soc_axis.xaxis.set_major_locator(MaxNLocator(nbins=5))
        grid_axis.xaxis.set_major_formatter(FormatStrFormatter("%.0f"))
        soc_axis.xaxis.set_major_formatter(FormatStrFormatter("%.0f"))

    handles = [
        Line2D(
            [0], [0], color=COLORS[strategy], linestyle=LINESTYLES[strategy],
            linewidth=1.6, label=strategy,
        )
        for strategy in STRATEGIES
    ]
    figure.legend(
        handles=handles, loc="upper center", bbox_to_anchor=(0.5, 0.985),
        ncol=3, frameon=False, handlelength=2.8, columnspacing=2.2,
    )
    figure.subplots_adjust(left=0.10, right=0.98, bottom=0.055, top=0.94, hspace=0.72, wspace=0.23)
    return figure


def main() -> None:
    data, observations = load_and_validate()
    figure = make_figure(data)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    png_path = OUTPUT_DIR / "figure_5_ems_scenario_comparison.png"
    pdf_path = OUTPUT_DIR / "figure_5_ems_scenario_comparison.pdf"
    figure.savefig(png_path, dpi=300, facecolor="white")
    figure.savefig(pdf_path, format="pdf", facecolor="white")
    plt.close(figure)

    print("Validated final mixed-integer EMS trajectories.")
    print("SoC source column: battery_soc (fraction), plotted as percentage.")
    print("Strategy styles: Deterministic solid; Fixed Uncertainty dashed; Adaptive Uncertainty dotted.")
    soc_values = pd.concat(
        [100.0 * data[scenario][strategy]["battery_soc"] for scenario, _ in SCENARIOS for strategy in STRATEGIES]
    )
    grid_values = pd.concat(
        [data[scenario][strategy]["grid_to_ev_kw"] for scenario, _ in SCENARIOS for strategy in STRATEGIES]
    )
    print(f"Observed SoC range: {soc_values.min():.3f}% to {soc_values.max():.3f}%")
    print(f"Shared grid-import scale: 0 to {grid_values.max() * 1.05:.3f} kW")
    for scenario, title in SCENARIOS:
        print(f"{title}: {observations[scenario]} observations per strategy")
    print(f"Saved: {png_path}")
    print(f"Saved: {pdf_path}")


if __name__ == "__main__":
    main()
