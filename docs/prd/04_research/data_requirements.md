# Data Requirements

## Dataset
- **Source:** Internal project directory (`data/*.csv`), originally provided by Dinas Perhubungan DKI Jakarta or related smart city platforms.
- **Scope:** Jakarta City Traffic Data (Year 2025).

## Data Structure (Variables)
- **Timestamp (`datetime`):** The exact time of recording. Must be parsed into a Pandas DatetimeIndex for time-series analysis.
- **Road Name (`road_name`):** Identifier for the location of the observation.
- **Direction (`direction`):** Traffic flow direction (e.g., INBOUND, OUTBOUND).
- **Vehicle Volume (`vol_smp` / `vehicle_total`):** The primary target variable representing traffic density.
- **Average Speed (`avg_speed`):** Secondary variable (in km/h) to assess congestion severity.
- **Coordinates (`latitude`, `longitude`):** Optional fields used for map plotting.

## Preprocessing Rules
1. **Time-Series Conversion:** Set the `timestamp` column as the DataFrame index.
2. **Aggregation:** Resample data into strict hourly intervals (`asfreq("h")`). If multiple records exist per hour, aggregate them.
3. **Missing Data Handling:** Use linear interpolation (`interpolate(limit_direction="both")`) to fill small gaps in the time-series. If gaps are too large, drop the invalid rows (`dropna()`).
4. **Validation:** A road must have a continuous time-series of at least 72 points to qualify for ARIMA modeling.
