# Adaptive Uncertainty-Aware Energy Management for Solar-Powered EV Charging

## Project Overview

This project develops and evaluates a **simulation-based energy
management system (EMS)** for a solar-powered electric vehicle (EV)
charging station. It investigates how photovoltaic (PV) generation
forecasts, EV charging-demand forecasts, and their associated
uncertainties can inform battery and grid-energy management decisions.

The project uses historical PV and EV-demand data to build forecasting
models, estimate forecast uncertainty, integrate the resulting
information into a simulated charging-station environment, and compare
alternative EMS strategies.

**This is a simulation study.** It does not control or represent a live
EV charging station. Battery, grid, and operating parameters that are
not available from measured equipment data are treated as provisional
simulation assumptions and must be identified as such in reported
results.

## Objectives

1.  Prepare and align historical PV-generation and EV-charging-demand
    data.
2.  Train Random Forest regression models to forecast PV generation and
    EV demand.
3.  Evaluate forecast performance using MAE, RMSE, and R².
4.  Estimate uncertainty separately for PV generation and EV demand
    using forecast errors and adaptive uncertainty intervals.
5.  Integrate point forecasts and uncertainty bounds into a simulated
    EMS.
6.  Compare deterministic, fixed-uncertainty, and adaptive-uncertainty
    EMS strategies using operational metrics.

## Methodology

### 1. Data preparation

Historical PV and EV data are processed and aligned to a common time
resolution. The current EMS experiment uses a continuous five-minute
segment of the integrated dataset:

-   **22,430 observations**
-   **Five-minute sampling intervals**
-   **Start:** 9 March 2020, 03:00
-   **End:** 26 May 2020, 05:00

The integrated data originally contained time gaps. The initial
experiment therefore uses the identified longest continuous segment
rather than treating missing periods as regular five-minute
observations.

### 2. Forecasting

Separate Random Forest regression models are used for PV generation and
EV charging-demand forecasting. Forecast performance is assessed using
Mean Absolute Error (MAE), Root Mean Squared Error (RMSE), and the
coefficient of determination (R²).

### 3. Uncertainty estimation

Forecast uncertainty is evaluated separately for PV generation and EV
demand. Forecast errors are used to construct uncertainty bounds, with
adaptive uncertainty estimates updated as new forecast errors become
available.

For EMS operation: - A lower PV-generation bound represents a
conservative estimate of available solar power. - An upper EV-demand
bound represents a conservative estimate of charging demand.

These bounds are estimates; they do not guarantee that every future
observation will fall within them.

### 4. EMS simulation

The integrated dataset supplies actual values, point forecasts, and
uncertainty bounds to the simulated EMS.

The initial prototype compares three strategies:

  -----------------------------------------------------------------------
  Strategy                            Forecast information used
  ----------------------------------- -----------------------------------
  Deterministic EMS                   PV and EV point forecasts

  Fixed-uncertainty EMS               Point forecasts with fixed
                                      error-based margins

  Adaptive-uncertainty EMS            Adaptive lower PV and upper EV
                                      bounds
  -----------------------------------------------------------------------

The current controller is a **rule-based EMS prototype**, not a
mathematical optimisation solver. It uses forecast information to
determine battery charging or discharging, then evaluates grid import
and surplus energy against actual PV generation and EV demand.

## Provisional Simulation Parameters

The following are initial simulation assumptions, not measurements from
a physical charging station.

  Parameter                                 Initial value
  --------------------------------------- ---------------
  Battery capacity                                100 kWh
  Maximum battery charging power                    25 kW
  Maximum battery discharging power                 25 kW
  Minimum battery state of charge (SoC)               10%
  Maximum battery SoC                                 90%
  Initial battery SoC                                 50%
  Charging efficiency                                 95%
  Discharging efficiency                              95%
  Scheduling interval                           5 minutes
  Maximum grid import                              100 kW

These assumptions should be subjected to sensitivity analysis and
clearly reported in any academic publication.

## Evaluation Metrics

### Forecasting metrics

-   MAE
-   RMSE
-   R²
-   Empirical prediction-interval coverage
-   Average prediction-interval width

### EMS operational metrics

-   Grid energy imported (kWh)
-   PV energy generated (kWh)
-   Surplus PV energy (kWh)
-   PV utilisation (%)
-   Unmet EV demand (kWh)
-   Battery energy throughput (kWh)
-   Battery SoC over time

A fair comparison between EMS strategies must account for battery energy
at the beginning and end of the evaluation period. The initial prototype
produced different final SoC values across strategies, so a common
terminal-SoC condition or a carefully defined equivalent accounting
treatment is required before making definitive grid-energy comparisons.

## Repository Structure

The repository is organised around data, models, notebooks, and
experiment outputs. Exact contents may evolve during development.

``` text
EV-Energy-Management/
├── dataset/
│   └── raw/
├── models/
├── notebooks/
│   └── archive/
├── results/
│   ├── figures/
│   └── CSV files containing forecasts and evaluation results
├── requirements.txt
├── PROJECT_STATUS.md
├── README.md
└── LICENSE
```

## Running the Project

The project is developed using Python in Google Colab.

1.  Clone the repository or open the project notebook in Google Colab.
2.  Install the required Python packages using `requirements.txt`.
3.  Ensure that required input datasets are available in the expected
    dataset directory.
4.  Run notebook cells in order, beginning with data preparation and
    forecasting.
5.  Load the saved forecasting and uncertainty results.
6.  Prepare the integrated PV--EV dataset and select a continuous
    evaluation segment.
7.  Configure the provisional EMS parameters.
8.  Run the EMS strategies and generate comparison tables and figures.

Install dependencies with:

``` bash
pip install -r requirements.txt
```

The exact notebook execution order and input-file requirements should be
documented alongside the notebooks as the workflow is finalised.

## Current Development Status

### Completed or available in the current workflow

-   Historical PV and EV data preparation.
-   PV and EV Random Forest forecasting workflows.
-   Forecast performance evaluation and saved result files.
-   Separate PV and EV adaptive uncertainty evaluation.
-   Integration of PV and EV forecasts and uncertainty bounds.
-   Identification of irregular timestamp gaps and selection of a
    continuous simulation segment.
-   Initial battery and grid parameter configuration.
-   Initial rule-based simulations for deterministic, fixed-uncertainty,
    and adaptive-uncertainty strategies.
-   Preliminary operational comparison and battery/grid diagnostics.

### Remaining work

-   Refine the EMS so strategies are compared under consistent battery
    terminal conditions.
-   Validate energy balance, battery constraints, and grid-import
    calculations.
-   Review fixed-uncertainty calibration and adaptive-uncertainty inputs
    to prevent information leakage.
-   Evaluate sensitivity to battery capacity, power limits, grid limits,
    efficiencies, and other provisional assumptions.
-   Add an operating-cost model if suitable tariff assumptions are
    selected.
-   Produce final plots and tables for forecasting, uncertainty, battery
    SoC, grid imports, and PV utilisation.
-   Document the final simulation procedure, assumptions, and
    limitations.
-   Update this README and `PROJECT_STATUS.md` to match the final
    validated implementation.

## Important Limitations

-   The EMS is simulated; no live charging station or physical battery
    is controlled.
-   Battery and grid parameters are provisional assumptions unless
    supported by measured data.
-   The current EMS is a rule-based prototype, not a completed
    optimisation-based controller.
-   Results from the longest continuous segment do not, by themselves,
    establish performance over the entire historical dataset.
-   Forecast uncertainty bounds are estimates and should be evaluated
    for empirical coverage and interval width.
-   Preliminary strategy comparisons are not final findings until
    terminal battery conditions and energy accounting are made
    comparable.

## Reproducibility and Data Handling

-   Keep data-processing, forecasting, uncertainty-estimation, and EMS
    steps reproducible in the notebooks.
-   Record package versions and simulation parameters for each final
    experiment.
-   Do not commit access tokens, passwords, private keys, or other
    credentials.
-   Check dataset licensing and redistribution permissions before
    committing raw or processed data to a public repository.
-   Store generated models and results in the designated project
    directories.

## License

See the `LICENSE` file for the terms that apply to this repository.
Dataset licensing and usage conditions may be separate from the
repository license.
