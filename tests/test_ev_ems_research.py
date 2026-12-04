import numpy as np
import pandas as pd

from src.ev_ems_research import EMSConfig, add_leakage_safe_intervals, normalize_pv_measurements, rolling_conformal_bounds
from src.ev_ems_research import simulate_mpc, evaluate_strategies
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
