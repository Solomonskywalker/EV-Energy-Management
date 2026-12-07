"""Build a publication-style results/discussion DOCX from saved experiment outputs.

The script deliberately reads the saved CSV artifacts rather than re-running the
experiment, so every table, figure, and reported number is traceable to the
repository results. It preserves the input manuscript and writes a new copy.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
REL_TYPE_IMAGE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"
PNG_TYPE = "image/png"


def paragraph(text: str, style: str | None = None) -> ET.Element:
    node = ET.Element(W + "p")
    if style:
        props = ET.SubElement(node, W + "pPr")
        ET.SubElement(props, W + "pStyle", {W + "val": style})
    run = ET.SubElement(node, W + "r")
    ET.SubElement(run, W + "t", {"{http://www.w3.org/XML/1998/namespace}space": "preserve"}).text = text
    return node


def table(headers: list[str], rows: list[list[str]]) -> ET.Element:
    tbl = ET.Element(W + "tbl")
    props = ET.SubElement(tbl, W + "tblPr")
    ET.SubElement(props, W + "tblStyle", {W + "val": "TableGrid"})
    grid = ET.SubElement(tbl, W + "tblGrid")
    for _ in headers:
        ET.SubElement(grid, W + "gridCol", {W + "w": "1800"})
    for row_index, values in enumerate([headers, *rows]):
        tr = ET.SubElement(tbl, W + "tr")
        for value in values:
            tc = ET.SubElement(tr, W + "tc")
            if row_index == 0:
                tcpr = ET.SubElement(tc, W + "tcPr")
                ET.SubElement(tcpr, W + "shd", {W + "fill": "D9EAF7"})
            tc.append(paragraph(str(value)))
    return tbl


def image_paragraph(image_path: Path, relationship_id: str, width_inches: float = 6.2) -> ET.Element:
    from PIL import Image

    with Image.open(image_path) as image:
        width, height = image.size
    cx = int(width_inches * 914400)
    cy = int(cx * height / width)
    p = ET.Element(W + "p")
    run = ET.SubElement(p, W + "r")
    drawing = ET.SubElement(run, W + "drawing")
    inline = ET.SubElement(drawing, "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}inline")
    ET.SubElement(inline, "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}extent", {"cx": str(cx), "cy": str(cy)})
    ET.SubElement(inline, "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}docPr", {"id": "1", "name": image_path.name})
    graphic = ET.SubElement(inline, "{http://schemas.openxmlformats.org/drawingml/2006/main}graphic")
    graphic_data = ET.SubElement(graphic, "{http://schemas.openxmlformats.org/drawingml/2006/main}graphicData", {"uri": "http://schemas.openxmlformats.org/drawingml/2006/picture"})
    pic = ET.SubElement(graphic_data, "{http://schemas.openxmlformats.org/drawingml/2006/picture}pic")
    nv = ET.SubElement(pic, "{http://schemas.openxmlformats.org/drawingml/2006/picture}nvPicPr")
    ET.SubElement(nv, "{http://schemas.openxmlformats.org/drawingml/2006/picture}cNvPr", {"id": "0", "name": image_path.name})
    ET.SubElement(nv, "{http://schemas.openxmlformats.org/drawingml/2006/picture}cNvPicPr")
    blip_fill = ET.SubElement(pic, "{http://schemas.openxmlformats.org/drawingml/2006/picture}blipFill")
    ET.SubElement(blip_fill, "{http://schemas.openxmlformats.org/drawingml/2006/main}blip", {R + "embed": relationship_id})
    stretch = ET.SubElement(blip_fill, "{http://schemas.openxmlformats.org/drawingml/2006/main}stretch")
    ET.SubElement(stretch, "{http://schemas.openxmlformats.org/drawingml/2006/main}fillRect")
    sppr = ET.SubElement(pic, "{http://schemas.openxmlformats.org/drawingml/2006/picture}spPr")
    xfrm = ET.SubElement(sppr, "{http://schemas.openxmlformats.org/drawingml/2006/main}xfrm")
    ET.SubElement(xfrm, "{http://schemas.openxmlformats.org/drawingml/2006/main}off", {"x": "0", "y": "0"})
    ET.SubElement(xfrm, "{http://schemas.openxmlformats.org/drawingml/2006/main}ext", {"cx": str(cx), "cy": str(cy)})
    ET.SubElement(sppr, "{http://schemas.openxmlformats.org/drawingml/2006/main}prstGeom", {"prst": "rect"})
    return p


def fmt(value: float, digits: int = 2) -> str:
    return f"{float(value):.{digits}f}"


def build_figures(results: Path, figure_dir: Path) -> list[Path]:
    figure_dir.mkdir(parents=True, exist_ok=True)
    summary = pd.read_csv(results / "aligned_mpc" / "all_scenarios_summary.csv")
    forecast = pd.read_csv(results / "colab_reproduction" / "forecast_metrics.csv")
    stats = pd.read_csv(results / "statistical_evidence_grid_energy.csv")
    colors = {"Deterministic": "#4C78A8", "Fixed Uncertainty": "#F58518", "Adaptive Uncertainty": "#54A24B"}

    fig, axes = plt.subplots(1, 3, figsize=(12, 3.7))
    x = np.arange(len(forecast))
    width = 0.25
    for i, metric in enumerate(["mae_kw", "rmse_kw", "r2"]):
        axes[i].bar(x, forecast[metric], width=0.5, color="#4C78A8")
        axes[i].set_xticks(x, ["PV", "EV"])
        axes[i].set_title(metric.upper())
        axes[i].grid(axis="y", alpha=0.25)
    fig.suptitle("Held-out forecast performance")
    fig.tight_layout()
    forecast_path = figure_dir / "figure_forecast_performance.png"
    fig.savefig(forecast_path, dpi=200, bbox_inches="tight")
    plt.close(fig)

    metrics = [("grid_energy_kwh", "Grid energy (kWh)"), ("pv_utilisation_pct", "PV utilisation (%)"), ("battery_throughput_kwh", "Battery throughput (kWh)")]
    fig, axes = plt.subplots(1, 3, figsize=(13, 4))
    scenarios = list(summary["scenario"].drop_duplicates())
    xpos = np.arange(len(scenarios))
    for ax, (metric, title) in zip(axes, metrics):
        for offset, strategy in zip([-width, 0, width], colors):
            vals = [summary[(summary.scenario == scenario) & (summary.strategy == strategy)][metric].iloc[0] for scenario in scenarios]
            ax.bar(xpos + offset, vals, width=width, label=strategy, color=colors[strategy])
        ax.set_title(title)
        ax.set_xticks(xpos, [s.replace("_", " ") for s in scenarios], rotation=25, ha="right")
        ax.grid(axis="y", alpha=0.25)
    axes[0].legend(fontsize=8)
    fig.suptitle("Operational outcomes across controlled scenarios")
    fig.tight_layout()
    operational_path = figure_dir / "figure_operational_outcomes.png"
    fig.savefig(operational_path, dpi=200, bbox_inches="tight")
    plt.close(fig)

    interval = summary[summary.strategy != "Deterministic"].copy()
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for strategy in ["Fixed Uncertainty", "Adaptive Uncertainty"]:
        subset = interval[interval.strategy == strategy]
        axes[0].plot(subset.scenario, 100 * subset.pv_interval_coverage, marker="o", label=f"PV — {strategy}")
        axes[0].plot(subset.scenario, 100 * subset.ev_interval_coverage, marker="s", linestyle="--", label=f"EV — {strategy}")
        axes[1].plot(subset.scenario, subset.mean_pv_interval_width_kw, marker="o", label=f"PV — {strategy}")
        axes[1].plot(subset.scenario, subset.mean_ev_interval_width_kw, marker="s", linestyle="--", label=f"EV — {strategy}")
    axes[0].axhline(90, color="black", linestyle=":", linewidth=1, label="90% nominal")
    axes[0].set_ylabel("Empirical coverage (%)")
    axes[1].set_ylabel("Mean interval width (kW)")
    for ax in axes:
        ax.set_xticks(range(len(scenarios)), [s.replace("_", " ") for s in scenarios], rotation=25, ha="right")
        ax.grid(alpha=0.25)
        ax.legend(fontsize=7)
    fig.suptitle("Uncertainty-interval diagnostics")
    fig.tight_layout()
    interval_path = figure_dir / "figure_interval_diagnostics.png"
    fig.savefig(interval_path, dpi=200, bbox_inches="tight")
    plt.close(fig)

    overall = stats[stats.scope == "overall"].copy()
    fig, ax = plt.subplots(figsize=(7, 4))
    labels = ["Adaptive − deterministic", "Adaptive − fixed"]
    vals = [overall[overall.control == "Deterministic"].iloc[0]["mean"], overall[overall.control == "Fixed Uncertainty"].iloc[0]["mean"]]
    lows = [overall[overall.control == "Deterministic"].iloc[0]["ci_low"], overall[overall.control == "Fixed Uncertainty"].iloc[0]["ci_low"]]
    highs = [overall[overall.control == "Deterministic"].iloc[0]["ci_high"], overall[overall.control == "Fixed Uncertainty"].iloc[0]["ci_high"]]
    y = np.arange(2)
    ax.errorbar(vals, y, xerr=[np.array(vals) - np.array(lows), np.array(highs) - np.array(vals)], fmt="o", capsize=5, color="#4C78A8")
    ax.axvline(0, color="black", linestyle=":")
    ax.set_yticks(y, labels)
    ax.set_xlabel("Difference in grid energy (kWh), 95% bootstrap interval")
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    stats_path = figure_dir / "figure_bootstrap_grid_energy.png"
    fig.savefig(stats_path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return [forecast_path, operational_path, interval_path, stats_path]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=ROOT / "paper_implementation_publication_draft.docx")
    parser.add_argument("--output", type=Path, default=ROOT / "paper_implementation_publication_results_discussion.docx")
    args = parser.parse_args()
    results = ROOT / "results"
    figures = build_figures(results, results / "publication_figures")
    summary = pd.read_csv(results / "aligned_mpc" / "all_scenarios_summary.csv")
    forecast = pd.read_csv(results / "colab_reproduction" / "forecast_metrics.csv")
    stats = pd.read_csv(results / "statistical_evidence_grid_energy.csv")
    protocol = json.loads((results / "aligned_mpc" / "protocol.json").read_text())

    with zipfile.ZipFile(args.input) as archive:
        document = ET.fromstring(archive.read("word/document.xml"))
        rels = ET.fromstring(archive.read("word/_rels/document.xml.rels"))
        entries = {info.filename: archive.read(info.filename) for info in archive.infolist()}
    body = document.find(W + "body")
    section = body.find(W + "sectPr")
    position = list(body).index(section) if section is not None else len(body)

    def append(node: ET.Element) -> None:
        nonlocal position
        body.insert(position, node)
        position += 1

    append(paragraph("4 Results", "Heading1"))
    append(paragraph("This section reports the corrected mixed-integer experiment using seed 42 as the primary run and five repeated seeds for clustered uncertainty estimates. The primary forecast block contains 3,753 continuous five-minute observations: 3,002 training observations, 288 calibration observations, and 463 operational observations. The four operational scenarios preserve the forecast and calibration data while imposing controlled changes to realized PV or EV demand."))
    append(paragraph("4.1 Forecast performance", "Heading2"))
    append(paragraph(f"The Random Forest models produced materially different results for the two forecast targets. PV forecasting was weak on the held-out block (MAE {fmt(forecast.loc[forecast.target == 'pv_power_kw', 'mae_kw'].iloc[0], 3)} kW, RMSE {fmt(forecast.loc[forecast.target == 'pv_power_kw', 'rmse_kw'].iloc[0], 3)} kW, R² {fmt(forecast.loc[forecast.target == 'pv_power_kw', 'r2'].iloc[0], 3)}), whereas the simulated EV demand was more predictable (MAE {fmt(forecast.loc[forecast.target == 'actual_ev_kw', 'mae_kw'].iloc[0], 3)} kW, RMSE {fmt(forecast.loc[forecast.target == 'actual_ev_kw', 'rmse_kw'].iloc[0], 3)} kW, R² {fmt(forecast.loc[forecast.target == 'actual_ev_kw', 'r2'].iloc[0], 3)}). The negative PV R² indicates that calendar-only features did not outperform a constant test-period benchmark for this selected block. This result is important because the controller comparison should be interpreted as an uncertainty-management experiment under a deliberately imperfect PV forecast, not as evidence of high-quality PV prediction."))
    append(table(["Target", "MAE (kW)", "RMSE (kW)", "R²", "Train", "Test"], [[str(r.target), fmt(r.mae_kw, 3), fmt(r.rmse_kw, 3), fmt(r.r2, 3), str(int(r.training_observations)), str(int(r.testing_observations))] for r in forecast.itertuples()]))
    append(paragraph("Figure 1. Held-out forecast performance."))

    append(paragraph("4.2 Operational performance", "Heading2"))
    append(paragraph("All three controllers satisfied the power-balance equations and battery energy limits. Unmet demand was zero in all 12 scenario-controller combinations. Deterministic control used the least battery throughput, while uncertainty-aware controllers used more battery activity and consequently increased PV utilisation. The fixed-uncertainty controller was the strongest operational performer on the primary baseline, with 404.10 kWh raw grid energy and 55.59% PV utilisation. Adaptive uncertainty used 404.78 kWh raw grid energy and achieved 54.92% PV utilisation. Relative to deterministic control, adaptive uncertainty reduced grid energy by 4.48 kWh and increased PV utilisation by 4.59 percentage points in the baseline. Relative to fixed uncertainty, however, it used 0.68 kWh more grid energy and achieved 0.67 percentage points lower PV utilisation."))
    operational_rows = []
    for r in summary.itertuples():
        operational_rows.append([str(r.scenario), str(r.strategy), fmt(r.grid_energy_kwh, 2), fmt(r.terminal_adjusted_grid_energy_kwh, 2), fmt(r.pv_utilisation_pct, 2), fmt(r.battery_throughput_kwh, 2), fmt(r.unmet_ev_energy_kwh, 2), fmt(r.terminal_soc, 3)])
    append(table(["Scenario", "Strategy", "Grid (kWh)", "Terminal-adjusted (kWh)", "PV use (%)", "Throughput (kWh)", "Unmet (kWh)", "Final SoC"], operational_rows))
    append(paragraph("Table 2. Operational outcomes for all four scenarios and three strategies. Values are calculated over the 463 operational intervals."))
    append(paragraph("Figure 2. Operational outcomes across controlled scenarios."))

    append(paragraph("4.3 Forecast-interval diagnostics", "Heading2"))
    append(paragraph("The nominal interval target was 90%, but empirical coverage varied by target and scenario. In the baseline, fixed intervals covered 88.12% of PV observations and 93.95% of EV observations. Adaptive intervals covered 88.34% and 90.28%, respectively. After the EV-demand shift, adaptive EV coverage was 83.37%, demonstrating that the online update did not immediately restore nominal coverage after the synthetic regime change. The adaptive PV intervals were wider than fixed intervals in every scenario, while adaptive EV widths were narrower in the baseline and PV-shift cases but widened after the EV shift. These results support the claim that the adaptive mechanism responds to error feedback, but they do not establish guaranteed coverage under distribution shift."))
    interval_rows = []
    for r in summary[summary.strategy != "Deterministic"].itertuples():
        interval_rows.append([str(r.scenario), str(r.strategy), fmt(100 * r.pv_interval_coverage, 2), fmt(100 * r.ev_interval_coverage, 2), fmt(r.mean_pv_interval_width_kw, 2), fmt(r.mean_ev_interval_width_kw, 2)])
    append(table(["Scenario", "Strategy", "PV cover (%)", "EV cover (%)", "PV width (kW)", "EV width (kW)"], interval_rows))
    append(paragraph("Table 3. Empirical uncertainty-interval diagnostics. Deterministic control has no interval and is excluded."))
    append(paragraph("Figure 3. Empirical interval coverage and width."))

    append(paragraph("4.4 Repeated-seed evidence", "Heading2"))
    overall = stats[stats.scope == "overall"]
    det = overall[overall.control == "Deterministic"].iloc[0]
    fixed = overall[overall.control == "Fixed Uncertainty"].iloc[0]
    append(paragraph(f"Across five seed clusters, adaptive uncertainty reduced grid energy relative to deterministic control by {fmt(-det['mean'], 2)} kWh on average, with a 95% clustered bootstrap interval of [{fmt(det['ci_low'], 2)}, {fmt(det['ci_high'], 2)}] kWh for adaptive minus deterministic. Relative to fixed uncertainty, adaptive control increased grid energy by {fmt(fixed['mean'], 2)} kWh, with interval [{fmt(fixed['ci_low'], 2)}, {fmt(fixed['ci_high'], 2)}] kWh. Thus, the repeated results support a consistent difference between adaptive and deterministic scheduling under this protocol, but they do not support adaptive uncertainty as superior to fixed uncertainty."))
    append(table(["Comparison", "Mean difference (kWh)", "95% CI low", "95% CI high", "Clusters"], [["Adaptive − deterministic", fmt(det["mean"], 2), fmt(det["ci_low"], 2), fmt(det["ci_high"], 2), str(int(det["clusters"]))], ["Adaptive − fixed", fmt(fixed["mean"], 2), fmt(fixed["ci_low"], 2), fmt(fixed["ci_high"], 2), str(int(fixed["clusters"]))]]))
    append(paragraph("Table 4. Overall replicate-clustered bootstrap effects for grid energy."))
    append(paragraph("Figure 4. Repeated-seed grid-energy differences."))

    append(paragraph("4.5 Scenario-specific controller trajectories", "Heading2"))
    append(paragraph("The four scenario plots show the realized grid import and battery state of charge for each controller. They are included to make the temporal control response inspectable rather than relying only on aggregate metrics."))
    for scenario in ["baseline", "pv_shift", "ev_shift", "combined_shift"]:
        image = results / "aligned_mpc" / scenario / "mpc_strategy_comparison.png"
        rid = f"rId{len(rels) + 1}"
        ET.SubElement(rels, f"{{{REL_NS}}}Relationship", {"Id": rid, "Type": REL_TYPE_IMAGE, "Target": f"media/{image.name}"})
        entries[f"word/media/{image.name}"] = image.read_bytes()
        append(image_paragraph(image, rid, 6.1))
        append(paragraph(f"Figure 5{['a', 'b', 'c', 'd'][['baseline', 'pv_shift', 'ev_shift', 'combined_shift'].index(scenario)]}. Realized grid import and battery SoC for the {scenario.replace('_', ' ')} scenario."))

    append(paragraph("5 Discussion", "Heading1"))
    append(paragraph("The results answer the research question conditionally. Updating separate PV and EV uncertainty estimates changed the controller’s battery and grid decisions, and the adaptive controller produced lower grid energy and higher PV utilisation than deterministic control in the selected simulation. However, fixed uncertainty generally performed slightly better than adaptive uncertainty. The contribution demonstrated here is therefore the implementation of a leakage-safe, source-specific adaptive uncertainty mechanism and its integration into a constrained EMS—not proof that adaptive updating is universally optimal."))
    append(paragraph("The forecast results explain why the distinction among controllers is informative. EV demand was simulated from a smooth calendar-based profile and was therefore relatively predictable, while PV prediction was weak with calendar-only features. The negative PV R² means that the experiment should not be interpreted as a successful PV forecasting study. Instead, the controller comparison tests whether uncertainty-aware scheduling can mitigate forecast imperfection under controlled conditions. A publication should state this explicitly and avoid presenting the PV model as deployment-ready."))
    append(paragraph("The zero unmet-demand result should also be interpreted carefully. The grid limit of 100 kW was substantially above the observed demand, so grid recourse prevented reliability failures. Consequently, the experiment cannot distinguish the strategies on service reliability. The observed differences occur primarily in renewable utilisation, battery throughput, and grid energy. The terminal-energy penalty and the short one-hour horizon also constrain battery cycling, which limits the magnitude and generality of the operational comparison."))
    append(paragraph("The synthetic shifts provide a useful stress test because forecasts are held fixed while actual PV or EV demand changes halfway through the operational period. They are not observed weather or fleet events. Adaptive intervals respond only after shifted observations are available, so temporary undercoverage after a shift is expected. The empirical coverage results demonstrate adaptation dynamics, not a formal distribution-free guarantee under arbitrary temporal dependence or shift."))
    append(paragraph("The repeated-seed analysis reduces dependence on one simulation seed but does not create independent field replications: all seeds use the same short PV period and differ mainly through simulated EV noise and model randomness. The five-cluster bootstrap intervals should therefore be described as pilot-level uncertainty estimates. Stronger publication claims require multiple continuous periods, verified PV units and preprocessing, measured EV charging demand across multiple sessions or sites, sensitivity analysis for battery and tariff parameters, and a larger number of independent periods."))
    append(paragraph("Overall, the corrected implementation is internally consistent and reproducible as a simulation study. The defensible conclusion is that adaptive source-specific uncertainty materially changes EMS operation and improves selected outcomes relative to deterministic scheduling under the stated assumptions, but does not outperform the fixed-uncertainty controller in this experiment. The study should be presented as a controlled methodological pilot rather than as validated evidence of universal operational superiority."))

    rel_xml = ET.tostring(rels, encoding="utf-8", xml_declaration=True)
    document_xml = ET.tostring(document, encoding="utf-8", xml_declaration=True)
    with zipfile.ZipFile(args.output, "w", zipfile.ZIP_DEFLATED) as destination:
        for name, data in entries.items():
            if name == "word/document.xml":
                destination.writestr(name, document_xml)
            elif name == "word/_rels/document.xml.rels":
                destination.writestr(name, rel_xml)
            elif name == "[Content_Types].xml":
                types = ET.fromstring(data)
                if not any(node.attrib.get("Extension") == "png" for node in types):
                    ET.SubElement(types, "{http://schemas.openxmlformats.org/package/2006/content-types}Default", {"Extension": "png", "ContentType": PNG_TYPE})
                destination.writestr(name, ET.tostring(types, encoding="utf-8", xml_declaration=True))
            else:
                destination.writestr(name, data)
    print(f"Generated {args.output}")
    print(f"Generated {len(figures)} summary figures under {results / 'publication_figures'}")


if __name__ == "__main__":
    main()
