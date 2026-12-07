"""Create a traceable aligned manuscript copy without changing the source DOCX.

Run only after run_aligned_experiment.py finishes all scenarios.
"""

from pathlib import Path
import csv
import json
import zipfile
import xml.etree.ElementTree as ET
import io

ROOT = Path(__file__).resolve().parents[1]
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def paragraph(text):
    node = ET.Element(W + "p")
    run = ET.SubElement(node, W + "r")
    ET.SubElement(run, W + "t").text = text
    return node


def main(output=None):
    source = ROOT / "Adaptive Uncertainty-Aware Energy Management for Solar-Powered EV Charging Systems Under Changing Operating Conditions(1)(1).docx"
    results = ROOT / "results" / "aligned_mpc"
    protocol = json.loads((results / "protocol.json").read_text())
    config = json.loads((results / "baseline" / "ems_experiment_config.json").read_text())
    with (results / "all_scenarios_summary.csv").open() as handle:
        rows = list(csv.DictReader(handle))
    with (ROOT / "results/colab_reproduction/forecast_metrics.csv").open() as handle:
        forecasts = list(csv.DictReader(handle))
    statistical_path = ROOT / "results" / "statistical_evidence_grid_energy.csv"
    statistical = []
    if statistical_path.exists():
        with statistical_path.open() as handle:
            statistical = list(csv.DictReader(handle))
    if len(rows) != 12 or {r["scenario"] for r in rows} != {"baseline", "pv_shift", "ev_shift", "combined_shift"}:
        raise ValueError("All four scenarios and three strategies must finish before manuscript generation")
    # Independently verify the saved realized trajectories, not just summaries.
    for row in rows:
        filename = row["strategy"].lower().replace(" ", "_") + "_mpc_results.csv"
        with (results / row["scenario"] / filename).open() as handle:
            trajectory = list(csv.DictReader(handle))
        if len(trajectory) != protocol["input_rows"] - 288:
            raise ValueError("Unexpected trajectory length")
        energy = float(config["battery_capacity_kwh"] * config["initial_soc"])
        for step in trajectory:
            pv, ev, charge, discharge, grid, unmet, curtailed, direct = (
                float(step[key]) for key in ("pv_generation_kw", "ev_demand_kw", "battery_charge_kw", "battery_to_ev_kw", "grid_to_ev_kw", "unmet_ev_demand_kw", "curtailed_pv_kw", "pv_to_ev_kw"))
            expected = energy + (
                float(config["charge_efficiency"]) * charge
                - discharge / float(config["discharge_efficiency"])
            ) * float(config["timestep_hours"])
            actual = float(step["battery_energy_kwh"])
            minimum = float(config["battery_capacity_kwh"] * config["battery_min_soc"])
            maximum = float(config["battery_capacity_kwh"] * config["battery_max_soc"])
            if abs(expected - actual) > 1e-6 or not minimum - 1e-6 <= actual <= maximum + 1e-6:
                raise ValueError("Saved battery trajectory fails conservation or energy bounds")
            if abs(pv - direct - charge - curtailed) > 1e-6 or abs(ev - direct - discharge - grid - unmet) > 1e-6:
                raise ValueError("Saved dispatch fails power balance")
            if grid > float(config["grid_limit_kw"]) + 1e-6 or max(charge, discharge) > max(float(config["max_charge_kw"]), float(config["max_discharge_kw"])) + 1e-6:
                raise ValueError("Saved dispatch exceeds power limits")
            energy = actual
    with zipfile.ZipFile(source) as archive:
        original = archive.read("word/document.xml")
        namespaces = {}
        for _, pair in ET.iterparse(io.BytesIO(original), events=("start-ns",)):
            namespaces[pair[0]] = pair[1]
            if not pair[0].startswith("ns"):
                ET.register_namespace(*pair)
        document = ET.fromstring(original)
        body = document.find(W + "body")
        # Correct the methodological paragraphs; retain bibliography and artwork.
        for node in body.findall(W + "p"):
            text = "".join(node.itertext())
            replacement = None
            if text.startswith("Historical PV generation data were obtained"):
                replacement = "Historical PV data originated from NREL PVDAQ system 1200. The legacy source inventory contains 209,963 observations from 2018–2019. This experiment uses its longest regular five-minute processed block (3,753 observations), rather than treating missing periods as consecutive intervals. The legacy channel scale has not been independently verified; results are conditional on the supplied processed kW series. Values outside 0–51.84 kW are excluded, not capped. This is a data-provenance limitation requiring resolution before publication."
            elif text.startswith("The dataset was imported into python"):
                replacement = "The supplied legacy processed series was imported with Pandas, timestamps were sorted and deduplicated, nonnumeric and out-of-range power values were excluded, and the longest continuous five-minute block was selected. The earlier exploratory cleaning of nighttime and repeated readings is not independently reconstructed by this experiment. The original raw-channel unit and cleaning audit remains outstanding; no claim is made that a capacity threshold establishes the meter scale."
            elif text.startswith(" A Random Forest Regression") or text.startswith("A Random Forest Regression"):
                replacement = "Separate Random Forest regressors predict PV generation and simulated EV demand from hour, month, day of year and day of week. Each uses 100 trees, random state 42 and minimum leaf size 2. The selected block is split chronologically: 3,002 training and 751 testing observations. MAE, RMSE and R² are reported on the held-out test block. Calendar covariates are known before the target interval; no measured lag features are used."
            if replacement:
                for child in list(node):
                    node.remove(child)
                node.append(paragraph(replacement).find(W + "r"))
        additions = [
            "Implementation-aligned experimental methods and results",
            "The following sections specify the executable experiment and supersede any conflicting preliminary descriptions or table values in the draft. These are simulation results, not field validation or a claim of adaptive superiority.",
            "3.6 Separate uncertainty calibration and causal scheduling",
            f"The test forecast block spans {protocol['start']} through {protocol['end']}. Its first 288 observations are calibration only, leaving {protocol['input_rows'] - 288} operational intervals. Fixed uncertainty uses the ceil((n+1)×0.90)-th absolute-residual quantile from the disjoint initial calibration block. Adaptive uncertainty initializes the same separate PV and EV radii, then applies an online adaptive-conformal update after each observed interval: a miss increases the next radius and a covered observation decreases it. Bounds are prediction ± radius with nonnegative clipping. The target is 90% marginal coverage per source, not guaranteed joint coverage or a guarantee under arbitrary shift. Coverage and interval width are empirical diagnostics.",
            "3.7 Energy-management model and execution",
            "A 12-step (one-hour) linear MPC runs every five minutes. The current point forecast and currently available margins are held constant across its horizon; future rows' updated forecasts or residuals are not accessible. Deterministic control uses point forecasts, fixed control uses fixed PV lower/EV upper bounds, and adaptive control uses rolling PV lower/EV upper bounds. This is conservative-bound planning, not a proof of multistage robust optimality.",
            "Power equalities are PV_to_EV + charge + curtailment = forecast_PV and PV_to_EV + discharge + grid + unmet = forecast_EV. Battery energy evolves as E_next = E + 0.95×charge×Δt − discharge×Δt/0.95, with Δt=1/12 h. Battery capacity is 100 kWh, limits 10–90 kWh, initial energy 50 kWh, charge/discharge limits 30 kW and grid limit 100 kW. The objective weights grid energy at 0.15 per kWh, unmet energy at 100, curtailment at 0.01, throughput at 0.001 and terminal deviation from 50 kWh at 10 per kWh. These are study assumptions, not measured tariffs or fitted physical parameters.",
            "Only the first mixed-integer optimization action is executed. The first horizon interval uses the measured current PV and EV values; later intervals use the current point forecast and uncertainty margins held persistently. A binary battery-mode variable prevents simultaneous charging and discharging. Grid recourse covers residual demand up to 100 kW, and the realized battery state is updated from the executed action. The terminal target is soft, not an exact realized equality. Reported equivalent grid-energy accounting is raw grid energy + (initial battery energy − final battery energy)/0.95. This signed bookkeeping adjustment is not an additional physical dispatch. Actual final SoC is reported separately.",
            "3.8 Controlled changing-condition scenarios",
            "Four scenarios share forecasts, calibration, initial battery energy and constraints. The baseline has unchanged observations. Halfway through the operational block, PV actuals are multiplied by 0.60, EV actuals by 1.50, or both. These are explicitly synthetic shifts imposed on historical PV and simulated demand, not observed weather or fleet events. Forecasts remain unchanged to expose residual-distribution changes. Rolling intervals respond only after shifted outcomes have been observed. Before/after summaries report coverage, interval width and realized operations; whole-run terminal accounting is used for cross-strategy energy comparisons.",
            "4. Preliminary aligned results",
        ]
        for row in forecasts:
            additions.append(f"Forecast {row['target']}: MAE {float(row['mae_kw']):.4f} kW; RMSE {float(row['rmse_kw']):.4f} kW; R² {float(row['r2']):.4f}.")
        for row in rows:
            additions.append(f"{row['scenario']} — {row['strategy']}: grid {float(row['grid_energy_kwh']):.3f} kWh; terminal-adjusted grid {float(row['terminal_adjusted_grid_energy_kwh']):.3f} kWh; unmet {float(row['unmet_ev_energy_kwh']):.3f} kWh; PV utilization {float(row['pv_utilisation_pct']):.2f}%; final SoC {float(row['terminal_soc']):.4f}.")
            if row["strategy"] != "Deterministic":
                additions.append(f"Interval diagnostics: PV coverage {100 * float(row['pv_interval_coverage']):.2f}%, mean width {float(row['mean_pv_interval_width_kw']):.3f} kW; EV coverage {100 * float(row['ev_interval_coverage']):.2f}%, mean width {float(row['mean_ev_interval_width_kw']):.3f} kW. These diagnostics describe this strategy's own bounds.")
        additions += [
            "4.1 Repeated-seed statistical evidence",
        ]
        for row in statistical:
            additions.append(f"{row['scope']} — adaptive minus {row['control']} grid energy: mean {float(row['mean']):.3f} kWh; 95% bootstrap interval [{float(row['ci_low']):.3f}, {float(row['ci_high']):.3f}] across {int(row['clusters'])} seed clusters.")
        additions += [
            "4.2 Interpretation and limitations",
            "Under the present parameterization, the combination of a strong terminal-energy penalty and constant forecast values across the short horizon can suppress battery cycling. If operations are numerically indistinguishable across uncertainty strategies, this is a limitation of the experiment's ability to distinguish controllers, not evidence that uncertainty is operationally irrelevant in general. No parameters were tuned to force adaptive control to win.",
            "The calendar-only PV model has weak held-out performance on this selected short block. The repeated-seed analysis provides limited pilot-level uncertainty estimates, but five seed clusters do not establish universal statistical significance. Results do not establish that adaptive uncertainty universally reduces cost or improves renewable utilization. With a 100 kW grid connection, reliability differences may be absent because grid recourse can cover demand. The short continuous block, simulated EV demand, unverified legacy PV-channel units, persistence horizon assumption and synthetic shifts limit generalization. There is no measured-EV validation or verified deployment result. Further data validation, longer multi-period evaluation and parameter sensitivity analysis are required before stronger effectiveness claims.",
        ]
        section = body.find(W + "sectPr")
        position = list(body).index(section) if section is not None else len(body)
        for text in additions:
            body.insert(position, paragraph(text))
            position += 1
        output = Path(output) if output else ROOT / "paper_implementation_aligned.docx"
        # Preserve unused namespace declarations referenced by Word's
        # compatibility attributes (e.g. mc:Ignorable="w14 w15").
        serialized = ET.tostring(document, encoding="unicode")
        for prefix, uri in namespaces.items():
            attribute = "xmlns:" + prefix if prefix else "xmlns"
            if f'{attribute}="' not in serialized:
                document.set(attribute, uri)
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as destination:
            for entry in archive.infolist():
                destination.writestr(entry, ET.tostring(document, encoding="utf-8", xml_declaration=True) if entry.filename == "word/document.xml" else archive.read(entry.filename))
    print(f"Validated {len(rows)} trajectories and generated {output}")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    main(output=args.output)
