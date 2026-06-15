# Backend Requirements

## 1. Framework & Services
- **Framework:** FastAPI (`api.py`) running on Uvicorn.
- **Responsibilities:** Handling HTTP routing, parameter validation, executing business logic (ARIMA modeling, data aggregation), and serving static files (the HTML dashboard).

## 2. Business Logic Implementation
- **ARIMA Processing:** The backend acts as an orchestrator. Upon receiving a `/study` request, it must:
  1. Load traffic data (`research_data.py`).
  2. Extract the specific road's time series.
  3. Invoke `run_arima_study()`.
  4. Return a structured JSON response preventing Python tracebacks from leaking.
- **Map Generation:** The backend dynamically generates an HTML map string using Folium and serves it directly as an `HTMLResponse`.

## 3. Error Handling
- **Missing Data:** If a requested road is not found, return `HTTPException(404)`.
- **Insufficient Data:** If a time series is too short for ARIMA (requires minimum 72 data points), return `HTTPException(400)` with an informative message.
- **Validation:** Rely on FastAPI's `Query` validation for strict parameter enforcement (e.g., ensuring `direction` is one of `BOTH`, `INBOUND`, or `OUTBOUND`).

## 4. Performance Optimizations
- Implemented `@lru_cache(maxsize=1)` for the master dataset load to avoid reading massive CSVs repeatedly from disk.
