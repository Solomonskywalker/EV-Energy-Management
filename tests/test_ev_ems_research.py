import numpy as np
import pandas as pd
import pytest

from src.ev_ems_research import EMSConfig, add_adaptive_conformal_intervals, add_leakage_safe_intervals, adaptive_conformal_bounds, normalize_pv_measurements, rolling_conformal_bounds
from src.ev_ems_research import simulate_mpc, evaluate_strategies
from src.statistical_evidence import bootstrap_clustered_mean_ci, summarize_paired_results
from scripts.build_integrated_forecasts import real_ev_demand_from_acn
from scripts.fetch_acn_data import fetch
from dataclasses import replace


def test_intervals_do_not_use_current_observation():
    actual = np.array([0, 0, 0, 0, 100.0, 0.0])
    predicted = np.zeros(6)
    bounds = rolling_conformal_bounds(actual, predicted, calibration_window=4, min_calibration=2)
    assert np.isnan(bounds.loc[1, "upper"])
    assert bounds.loc[4, "upper"] == 0
    assert bounds.loc[5, "upper"] > 0


def test_pv_policy_is_explicit_and_audited():
    frame, report = normalize_pv_measurements(pd.DataFrame({"ac_power_metered_kw_4197": [1.0, -1.0, 60.0]}))
    assert frame.loc[0, "pv_power_kw"] == 1.0
    assert frame.loc[1:, "pv_power_kw"].isna().all()
    assert report["negative_count"] == 1
    assert report["above_capacity_count"] == 1


def test_interval_columns_are_added_without_row_reordering():
    frame = pd.DataFrame({"actual": [1, 2, 3], "predicted": [1, 1, 2]})
    result = add_leakage_safe_intervals(frame, actual_col="actual", prediction_col="predicted", prefix="ev", min_calibration=1)
    assert result.index.tolist() == [0, 1, 2]
    assert "upper_bound_ev" in result
    assert EMSConfig().terminal_soc == EMSConfig().initial_soc


def test_adaptive_conformal_updates_only_after_observation():
    actual = np.array([0., 0., 0., 0., 10., 10., 10., 10.])
    predicted = np.zeros(len(actual))
    bounds = adaptive_conformal_bounds(actual, predicted, calibration_window=4, step_size=1.0)
    assert np.isnan(bounds.loc[3, "radius"])
    assert bounds.loc[4, "radius"] == 0.0
    assert bounds.loc[5, "radius"] > bounds.loc[4, "radius"]
    frame = pd.DataFrame({"actual": actual, "predicted": predicted})
    result = add_adaptive_conformal_intervals(frame, actual_col="actual", prediction_col="predicted", prefix="ev", calibration_window=4)
    assert result.index.tolist() == list(range(len(actual)))
    assert result.loc[4, "interval_available_ev"]


def _example():
    return pd.DataFrame({"timestamp": pd.date_range("2018-01-01", periods=10, freq="5min"),
                         "actual_pv_kw": [0.] * 10, "predicted_pv_kw": [0.] * 10,
                         "actual_ev_kw": [20.] * 10, "predicted_ev_kw": [10.] * 10})


def test_future_observations_do_not_change_first_dispatch():
    config = replace(EMSConfig(), fixed_calibration_window=3)
    for strategy in ("Deterministic", "Fixed Uncertainty", "Adaptive Uncertainty"):
        data = _example()
        other = data.copy()
        other.loc[4:, ["actual_ev_kw", "predicted_ev_kw"]] = 80.
        outputs = []
        for sample in (data, other):
            for prefix in ("pv", "ev"):
                sample = add_leakage_safe_intervals(sample, actual_col=f"actual_{prefix}_kw", prediction_col=f"predicted_{prefix}_kw", prefix=prefix, min_calibration=2)
            outputs.append(simulate_mpc(sample, strategy, config))
        np.testing.assert_allclose(outputs[0].iloc[0][["battery_charge_kw", "battery_to_ev_kw", "grid_to_ev_kw"]].astype(float), outputs[1].iloc[0][["battery_charge_kw", "battery_to_ev_kw", "grid_to_ev_kw"]].astype(float), atol=1e-5)


def test_grid_recourse_and_battery_energy_conservation():
    config = replace(EMSConfig(), fixed_calibration_window=3)
    result = simulate_mpc(_example(), "Deterministic", config)
    assert len(result) == 7
    assert result.unmet_ev_demand_kw.max() < 1e-6
    before = np.r_[config.initial_energy_kwh, result.battery_energy_kwh.to_numpy()[:-1]]
    expected = before + (config.charge_efficiency * result.battery_charge_kw - result.battery_to_ev_kw / config.discharge_efficiency) * config.timestep_hours
    np.testing.assert_allclose(result.battery_energy_kwh, expected, atol=1e-8)
    assert result.pv_balance_error_kw.abs().max() < 1e-8
    assert result.ev_balance_error_kw.abs().max() < 1e-8
    summary = evaluate_strategies({"Deterministic": result}, config)
    assert summary.grid_energy_kwh.iloc[0] > 0
    assert ((result.battery_charge_kw > 1e-7) & (result.battery_to_ev_kw > 1e-7)).sum() == 0


def test_statistical_summary_bootstraps_replicates_not_scenarios():
    rows = []
    for replicate, offset in (("r1", 0.0), ("r2", 1.0), ("r3", -1.0)):
        for scenario in ("baseline", "shift"):
            rows.extend([
                {"replicate": replicate, "scenario": scenario, "block": scenario, "strategy": "Deterministic", "grid_energy_kwh": 10.0 + offset},
                {"replicate": replicate, "scenario": scenario, "block": scenario, "strategy": "Fixed Uncertainty", "grid_energy_kwh": 9.0 + offset},
                {"replicate": replicate, "scenario": scenario, "block": scenario, "strategy": "Adaptive Uncertainty", "grid_energy_kwh": 8.0 + offset},
            ])
    result = summarize_paired_results(pd.DataFrame(rows))
    assert set(result["control"]) == {"Deterministic", "Fixed Uncertainty"}
    assert set(result["clusters"]) == {3}
    assert set(result["scope"]) == {"overall", "baseline", "shift"}
    assert result.loc[(result["scope"] == "overall") & (result["control"] == "Deterministic"), "mean"].iloc[0] == -2.0
    assert bootstrap_clustered_mean_ci(pd.Series([1., 2., 3.]), pd.Series(["a", "b", "c"]))["n"] == 3


def test_acn_loader_aggregates_measured_current_without_silent_fallback(tmp_path):
    payload = {
        "sessions": [{
            "chargingCurrent": {
                "timestamps": ["2018-01-01T00:00:00Z", "2018-01-01T00:05:00Z"],
                "current": [10.0, 20.0],
            }
        }]
    }
    source = tmp_path / "acn.json"
    source.write_text(__import__("json").dumps(payload))
    timestamps = pd.Series(pd.date_range("2018-01-01", periods=2, freq="5min"))
    result = real_ev_demand_from_acn(source, timestamps)
    np.testing.assert_allclose(result.to_numpy(), [2.08, 4.16])


def test_acn_loader_accepts_direct_api_items_shape(tmp_path):
    payload = {"_items": [{
        "pilotSignal": {
            "timestamps": ["2018-01-01T00:00:00Z"],
            "pilot": [16.0],
        }
    }]}
    source = tmp_path / "acn-items.json"
    source.write_text(__import__("json").dumps(payload))
    timestamps = pd.Series(pd.date_range("2018-01-01", periods=1, freq="5min"))
    result = real_ev_demand_from_acn(source, timestamps)
    np.testing.assert_allclose(result.to_numpy(), [3.328])


def test_acn_fetch_requires_token_without_creating_output(tmp_path, monkeypatch):
    monkeypatch.delenv("ACN_DATA_TOKEN", raising=False)
    output = tmp_path / "sessions.json"
    with pytest.raises(RuntimeError, match="ACN_DATA_TOKEN"):
        fetch("caltech", output, None, None)
    assert not output.exists()
