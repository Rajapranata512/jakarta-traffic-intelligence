# AI Agent Context: Data & API Contracts

## 1. Master Dataset Schema
The core historical dataset consists of rows containing the following primary columns:
- `datetime`: Timestamp of the record.
- `location`: Road segment name (needs normalization).
- `direction`: Traffic direction (`INBOUND`, `OUTBOUND`, `BOTH`).
- `Jumlah MC`, `Jumlah LV`, `Jumlah HV`, `Jumlah Kendaraan`: Raw vehicle counts.
- `VOL_SMP`: Processed passenger car equivalent volume (Primary Target for ARIMA).
- `AVG_SPD`: Average speed on the segment.

## 2. API Design Philosophy
The FastAPI backend serves dual purposes:
1.  **Frontend Support:** Providing endpoints tailored for rendering the Streamlit dashboard and the Premium Web Client.
2.  **External/Mobile Support:** Using the `/v1/` prefix for standardized, versioned REST endpoints.

## 3. Key Endpoint Contracts
- `GET /summary` or `/v1/summary`: Returns dataset metadata (row count, start/end dates, total roads).
- `GET /roads` or `/v1/roads`: Returns the unique list of road segments.
- `GET /snapshot/compact`: 
  - **Parameters:** `at` (datetime), `direction`, `source` (AUTO, LIVE, RESEARCH).
  - **Role:** Returns the current congestion status across the city.
  - **Logic:** If `source=AUTO` or `LIVE`, it fetches the latest live provider snapshot. If none exist, it falls back to the historical dataset at the provided time.
- `GET /road/{road_name}/study/compact`:
  - **Parameters:** `road_name`, `target`, `horizon`, `pmax`, `dmax`.
  - **Role:** Executes the ARIMA model synchronously, returning evaluation metrics, actual historical points, and forecasted points.

## 4. Handling Modes
- **Research Mode:** Queries strictly hit the historical CSV data. Used for tuning and thesis write-ups.
- **Live Mode:** Overlays external live traffic data (via background tasks) on top of the map. It does *not* stream continuous sensor data, but polls provider APIs periodically to emulate a real-time operational dashboard.
