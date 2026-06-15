# AI Agent Context: System Architecture

## 1. Hybrid Stack Overview
The project implements a dual-stack hybrid architecture to serve different user needs without cluttering a single interface.

### A. FastAPI Backend (Port 8000)
- **Role:** The core backend engine and public-facing server.
- **Responsibilities:**
  - Serves RESTful APIs (`/v1/...`).
  - Executes ARIMA modeling and data aggregation.
  - Serves the **Premium Web Client** (HTML/Vanilla JS/CSS) at `/client/compact`.
  - Serves dynamic map interfaces at `/client/map`.
- **Target Audience:** End-users and external integrations.

### B. Streamlit Dashboard (Port 8501)
- **Role:** Internal Research Dashboard.
- **Responsibilities:**
  - Provides deep-dive Exploratory Data Analysis (EDA) views.
  - Offers granular UI controls for tuning ARIMA parameters (p, d, q).
  - Displays validation metrics (RMSE, MAE, MAPE).
- **Target Audience:** The researcher/thesis author.

## 2. Background Tasks & Schedulers
The system relies on Windows PowerShell scripts (`scripts/`) acting as automated tasks:
- **`start_hybrid_stack.ps1`**: Orchestrates launching both FastAPI and Streamlit locally.
- **`run_hourly_import.ps1`**: Scheduled to import periodic traffic workbooks into the master dataset.
- **`run_live_snapshot_collection.ps1`**: Periodically fetches live traffic data (e.g., from TomTom) to cache the latest congestion overlay.

## 3. Directory Structure
- `api.py`: FastAPI server logic, endpoints, and file routing.
- `app.py`: Streamlit frontend logic.
- `frontend/`: Contains `compact_dashboard.html` (the clean public UI).
- `data/`: Local storage for dataset CSVs and geometry mappings.
- `utils/`: Core python modules handling EDA, data processing, metrics, and models.
- `scripts/`: PowerShell automation and startup scripts.
- `docs/prd/`: Human-readable Product Requirements Document.
