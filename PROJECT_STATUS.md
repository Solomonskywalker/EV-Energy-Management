# Project status and immediate decisions

## Confirmed from supplied files
- PVDAQ system ID: 1200.
- System name: Distributed Sun - BWI Hilton.
- Site: Linthicum Heights, Maryland, USA.
- Metadata DC capacity: 51.84 kW.
- Selected historical dataset: 2018-01-01 through 2019-12-31, 209,963 rows.
- Raw 2019-01-14 data has `ac_power_metered_kw__4197` readings up to 360, with nighttime values of 20 and a minimum of -20.
- The exploratory notebook contains several competing preprocessing paths; cell 36 prefers `ac_power__2751` (divides by 1000) when present, otherwise uses `ac_power_metered_kw__4197` without scaling unless values exceed 1000. This creates a risk of inconsistent units across files.

## Must resolve before final modelling
1. Establish the correct scale and semantics of channel 4197, using channel documentation and raw files.
2. Apply one consistent conversion and quality-control policy across all files.
3. Rebuild the cleaned 5-minute time series and save it to `dataset/processed/`.
4. Train separate PV and EV demand Random Forest models using chronological splits.
5. Calibrate separate PV and EV uncertainty intervals with rolling-window conformal calibration.
6. Compare deterministic, fixed-uncertainty, and adaptive-uncertainty EMS schedules.

## Reporting rule
Do not describe simulated EV demand as measured EV charging data. Do not claim adaptive uncertainty improves operations until the comparison metrics demonstrate it.
