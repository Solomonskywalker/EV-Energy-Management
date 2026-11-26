# Adaptive Uncertainty-Aware Energy Management for Solar-Powered EV Charging Systems

## Project structure

- `dataset/raw/`: original PVDAQ files and system metadata (preserve unchanged).
- `dataset/processed/`: cleaned/aligned datasets created by reproducible scripts. The existing processed CSV is retained as `*_legacy.csv` and must not be treated as the final cleaned dataset.
- `models/`: trained forecasting and calibration models.
- `results/figures/`: generated plots.
- `results/tables/`: result tables (CSV).
- `results/metrics/`: evaluation metrics (JSON/CSV).
- `notebooks/archive/`: original exploratory notebook, retained for traceability.
- `notebooks/`: new, short analysis notebooks if needed.
- `src/`: reusable pipeline scripts.
- `reports/`: project notes and paper-ready result summaries.

## Important data note

PVDAQ metadata lists system 1200 DC capacity as 51.84 kW. The selected measurement channel `ac_power_metered_kw__4197` contains values up to 360 and nighttime values around 20. The channel scale/meaning must be verified before applying a capacity-based filter or finalizing the target units. The original raw files are preserved.

## Reproducibility

Use Python 3.10–3.12. Do not copy a virtual environment between machines. Create a fresh environment and install `requirements.txt`.
