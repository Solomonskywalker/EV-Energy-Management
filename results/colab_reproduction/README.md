# Colab workflow reproduction

This directory stores artifacts produced by the repository implementation of
the relevant forecasting cells from the Colab notebooks. EV demand is
simulated because PVDAQ does not contain measured EV charging demand.

Expected outputs after running the pipeline:

- `ems_integrated_forecasts.csv`: one-step-ahead PV and simulated EV forecasts;
- `forecast_metrics.csv`: chronological 80/20 MAE, RMSE, and R² metrics;
- `forecast_config.json`: source, seed, and evaluation-window provenance.

The aligned EMS outputs are saved separately under `results/aligned_mpc/`.
