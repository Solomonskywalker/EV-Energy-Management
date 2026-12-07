"""Paired, block-aware summaries for repeated EMS experiments."""

from __future__ import annotations

import numpy as np
import pandas as pd


def paired_differences(frame: pd.DataFrame, treatment: str, control: str, metric: str) -> pd.Series:
    """Return treatment-minus-control differences paired by replicate and scenario."""
    index = [c for c in ("replicate", "scenario", "block") if c in frame.columns]
    if not index:
        raise ValueError("results need replicate/scenario/block identifiers for paired inference")
    pivot = frame.pivot_table(index=index, columns="strategy", values=metric, aggfunc="first")
    if treatment not in pivot or control not in pivot:
        raise ValueError("both treatment and control strategies are required")
    return (pivot[treatment] - pivot[control]).dropna()


def bootstrap_mean_ci(values: pd.Series | np.ndarray, *, seed: int = 42, samples: int = 5000, confidence: float = 0.95) -> dict:
    """Bootstrap a mean confidence interval over independent observations."""
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]
    if len(values) < 2:
        raise ValueError("at least two independent paired replicates are required")
    rng = np.random.default_rng(seed)
    draws = rng.choice(values, size=(samples, len(values)), replace=True).mean(axis=1)
    tail = (1.0 - confidence) / 2.0
    return {
        "n": int(len(values)),
        "mean": float(values.mean()),
        "median": float(np.median(values)),
        "ci_low": float(np.quantile(draws, tail)),
        "ci_high": float(np.quantile(draws, 1.0 - tail)),
    }


def bootstrap_clustered_mean_ci(values: pd.Series, clusters: pd.Series, *, seed: int = 42, samples: int = 5000, confidence: float = 0.95) -> dict:
    """Bootstrap cluster means so scenarios within one replicate are not pseudo-replicates."""
    frame = pd.DataFrame({"value": np.asarray(values, dtype=float), "cluster": np.asarray(clusters)})
    frame = frame[np.isfinite(frame["value"])]
    cluster_means = frame.groupby("cluster", sort=True)["value"].mean()
    result = bootstrap_mean_ci(cluster_means.to_numpy(), seed=seed, samples=samples, confidence=confidence)
    result["clusters"] = int(len(cluster_means))
    return result


def _summarize_scope(frame: pd.DataFrame, *, metric: str, scope: str) -> list[dict]:
    rows = []
    for treatment, control in (("Adaptive Uncertainty", "Deterministic"), ("Adaptive Uncertainty", "Fixed Uncertainty")):
        differences = paired_differences(frame, treatment, control, metric)
        if "replicate" in differences.index.names:
            clusters = differences.index.get_level_values("replicate")
        elif "block" in differences.index.names:
            clusters = differences.index.get_level_values("block")
        else:
            clusters = pd.Series(np.arange(len(differences)))
        result = bootstrap_clustered_mean_ci(differences.reset_index(drop=True), pd.Series(clusters))
        result.update({"scope": scope, "treatment": treatment, "control": control, "metric": metric})
        rows.append(result)
    return rows


def summarize_paired_results(
    frame: pd.DataFrame,
    *,
    metric: str = "grid_energy_kwh",
    include_scenarios: bool = True,
    include_overall: bool = True,
) -> pd.DataFrame:
    """Summarize paired treatment effects overall and by scenario.

    Replicates are the independent bootstrap clusters.  The overall result
    averages scenarios within each replicate; scenario rows preserve each
    scenario so a manuscript can report shift-specific uncertainty without
    treating scenarios as independent replicates.
    """

    if metric not in frame.columns:
        raise KeyError(f"metric not found: {metric}")
    rows = []
    if include_overall:
        rows.extend(_summarize_scope(frame, metric=metric, scope="overall"))
    if include_scenarios and "scenario" in frame.columns:
        for scenario, subset in frame.groupby("scenario", sort=True):
            rows.extend(_summarize_scope(subset, metric=metric, scope=str(scenario)))
    return pd.DataFrame(rows)
