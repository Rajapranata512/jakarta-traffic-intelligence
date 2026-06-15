# CLAUDE.md — Project Rules for AI Agents

> This file defines strict rules for any AI agent (Claude, Gemini, etc.) working on this codebase.
> Violating these rules will break the project's academic integrity, architecture, or user experience.

---

## 1. PROJECT IDENTITY

- **Name:** Real-Time Traffic Congestion Web Mapping Using Statistical Time-Series Regression Model
- **Type:** Academic Research Implementation (Thesis / Skripsi)
- **Domain:** Jakarta traffic congestion analysis & prediction
- **Language:** Primary codebase is Python + vanilla HTML/CSS/JS. All code comments and variable names may be in English or Indonesian — **do not "fix" language unless explicitly asked**.

---

## 2. ARCHITECTURE RULES — DO NOT BREAK

### 2.1 Hybrid Stack (Two Servers)

| Component | Port | Purpose | Entry Point |
|-----------|------|---------|-------------|
| **FastAPI** | 8000 | REST API + Premium Web Client | `api.py` |
| **Streamlit** | 8501 | Internal Research Dashboard | `app.py` |

**Rules:**
- `api.py` is the **single** FastAPI application file. Do NOT split it into multiple router files or create a `routers/` directory.
- `app.py` is the **single** Streamlit application file. Do NOT refactor it into a multi-page Streamlit app.
- Both servers run independently. They share only the `utils/` module and `data/` directory.

### 2.2 Directory Structure — LOCKED

```
WEB_ARIMA_template/
├── api.py                  # FastAPI server (DO NOT SPLIT)
├── app.py                  # Streamlit dashboard (DO NOT SPLIT)
├── requirements.txt        # Pinned dependencies
├── data/                   # CSV datasets, road_centerlines.json, live_history.db
├── docs/                   # PRD documents (READ-ONLY reference)
│   ├── ai_prd/             # AI agent context files
│   └── prd/                # Human-readable PRD sections
├── exports/                # Generated export files (CSV, MD)
├── frontend/               # Premium Web Client assets
│   ├── index.html          # Main HTML shell
│   ├── compact_dashboard.html  # Legacy (kept for fallback)
│   └── static/
│       ├── css/styles.css  # Single CSS file (design system)
│       └── js/app.js       # Single JS file (all logic)
├── logs/                   # Collector log files
├── scripts/                # PowerShell automation scripts
└── utils/                  # Python modules (business logic)
```

**Rules:**
- Do NOT create new top-level directories.
- Do NOT add new Python files to the project root. All Python modules go in `utils/`.
- Do NOT create additional CSS or JS files. `styles.css` and `app.js` are the **only** frontend asset files.
- Do NOT delete `compact_dashboard.html` — it is a legacy fallback.
- Do NOT modify files inside `docs/` — they are read-only reference documents.

### 2.3 Frontend Architecture — VANILLA ONLY

**The frontend uses:**
- Pure HTML5 (`index.html`)
- Vanilla CSS (`styles.css`) with CSS custom properties for theming
- Vanilla JavaScript (`app.js`) with no frameworks or libraries

**Rules:**
- Do NOT add React, Vue, Svelte, or any JS framework.
- Do NOT add Tailwind CSS, Bootstrap, or any CSS framework.
- Do NOT add npm, package.json, node_modules, or any Node.js tooling.
- Do NOT add Chart.js, D3.js, or any charting library — charts are rendered with inline SVG and HTML Canvas.
- Do NOT split `app.js` into multiple JS modules or use ES module imports.
- Do NOT add `<script>` tags for CDN libraries unless explicitly requested by the user.
- The only external resource loaded via CDN is **Google Fonts (Inter)**.

### 2.4 Static File Serving

- FastAPI mounts `/static` from `frontend/static/` via `StaticFiles`.
- The Premium Web Client is served at `/client/compact`.
- The interactive map is served at `/client/map`.
- Do NOT change these URL paths.

---

## 3. RESEARCH METHODOLOGY — DO NOT DEVIATE

### 3.1 Statistical Model: ARIMA Only

This project uses **ARIMA (AutoRegressive Integrated Moving Average)** exclusively.

**Rules:**
- Do NOT suggest or implement LSTM, GRU, Transformer, Prophet, XGBoost, or any other model.
- Do NOT replace ARIMA with SARIMA, SARIMAX, or VAR unless the user explicitly requests it.
- The model is **univariate** — it models one variable at a time (typically `vol_smp` or `vehicle_total`).
- Modeling is done **per-road, per-direction**.

### 3.2 Train/Test Split

- The split is **80% train / 20% test** — this is fixed by the thesis methodology.
- Do NOT change this ratio.

### 3.3 Order Selection

- ARIMA order `(p, d, q)` is selected via grid search on the training set, minimizing AIC.
- Parameters `pmax` and `dmax` control the search space (defaults: pmax=3, dmax=2).
- Do NOT replace grid search with `auto_arima` from `pmdarima` unless explicitly requested.

### 3.4 Required Error Metrics (ALL FOUR)

The following metrics MUST be calculated and displayed:
1. **MAE** (Mean Absolute Error)
2. **MSE** (Mean Squared Error)
3. **RMSE** (Root Mean Squared Error)
4. **MAPE** (Mean Absolute Percentage Error)

Do NOT remove any of these. Do NOT add custom metrics without user request.

### 3.5 Required Statistical Diagnostics

The following tests MUST be performed and their results displayed:
1. **ADF Test** (Augmented Dickey-Fuller) → stationarity check (p ≤ 0.05 = stationary)
2. **Ljung-Box Test** → residual white noise check (p > 0.05 = white noise)

These are displayed in the **Prediction tab** of the Premium Web Client under "Statistical Diagnostics".

### 3.6 Congestion Classification

Traffic status uses three categories based on Congestion Score (0–100):
- **Lancar** (Clear/Smooth) — low congestion
- **Padat** (Heavy) — moderate congestion
- **Macet** (Congested) — high congestion

**Rules:**
- Do NOT rename these categories to English (e.g., "Clear", "Heavy", "Congested").
- Do NOT change the scoring formula without user approval.
- These categories are also used as CSS class names (`.status.Lancar`, `.status.Padat`, `.status.Macet`).

### 3.7 Data Preprocessing

- Missing values are handled with **linear interpolation** (`limit_direction="both"`).
- Time series is resampled to **hourly frequency** using `asfreq("h")`.
- Minimum **72 data points** required for ARIMA modeling.
- Do NOT change interpolation method or minimum data point threshold.

---

## 4. API RULES

### 4.1 Endpoint Versioning

- All public endpoints use the `/v1/` prefix.
- Legacy endpoints (without `/v1/`) exist for backward compatibility — do NOT remove them.
- Do NOT create `/v2/` endpoints unless explicitly requested.

### 4.2 Key Endpoints (DO NOT RENAME OR REMOVE)

| Endpoint | Purpose |
|----------|---------|
| `GET /v1/summary` | Dataset metadata |
| `GET /v1/roads` | List of road segments |
| `GET /v1/snapshot/compact` | City-wide congestion snapshot |
| `GET /v1/eda/compact` | Exploratory data analysis |
| `GET /v1/road/{road_name}/study/compact` | ARIMA study for a specific road |
| `GET /v1/live/overlay` | Live traffic overlay data |
| `GET /v1/live/providers` | Provider status |
| `GET /v1/live/history/monitor` | Scheduler monitor |
| `GET /v1/exports/ranking/latest` | Model ranking export |
| `GET /v1/exports/ranking/generate` | Generate ranking batch |
| `GET /client/compact` | Serve Premium Web Client |
| `GET /client/map` | Serve Folium map |
| `GET /health` | Health check |

### 4.3 Response Contracts

- API responses use Pydantic models defined in `utils/api_contracts.py`.
- Do NOT change existing response field names — the frontend (`app.js`) depends on exact field names.
- The study endpoint returns a `diagnostics` object containing `adf_pvalue` and `ljungbox_pvalue`.
- The study endpoint returns a `metrics` object containing `rmse`, `mae`, `mse`, `mape`.

### 4.4 Dataset Caching

- `get_traffic()` uses `@lru_cache(maxsize=1)` — the dataset is loaded once into memory.
- Do NOT remove this cache or change it to load per-request.

---

## 5. FRONTEND RULES

### 5.1 Design System

- The CSS uses a **custom property (CSS variable) design system** defined in `:root` and `[data-theme="dark"]`.
- The default theme is **dark mode** (`data-theme="dark"` on `<html>`).
- Do NOT hardcode colors — always use `var(--token-name)`.
- Do NOT change the font from **Inter**.

### 5.2 Tab Structure (4 Tabs)

The Premium Web Client has exactly 4 tabs:

| Tab | ID | Purpose |
|-----|----|---------|
| Dashboard | `tab-dashboard` | Snapshot, map, alerts, live overlay, scheduler |
| Prediction | `tab-prediction` | ARIMA results, holdout chart, forecast, diagnostics |
| Analytics | `tab-analytics` | EDA metrics, trend, heatmap, quality, correlation, findings |
| Ranking | `tab-ranking` | Model performance comparison across roads |

**Rules:**
- Do NOT add or remove tabs without user approval.
- Do NOT rename tab IDs — `app.js` depends on `data-tab` attributes.

### 5.3 DOM Element IDs

`app.js` references elements by ID. These IDs are **contracts** — do NOT rename them:

**Critical IDs (incomplete list — see `app.js` Section 3 for the full list):**
- `road`, `direction`, `target` — control selects
- `summaryGrid`, `snapshotBody`, `roadAlerts` — dashboard display
- `studyMetrics`, `studyDiagnostics`, `holdoutComparisonChart`, `forecastList` — prediction display
- `edaMetrics`, `edaTrendSparkline`, `edaHeatmap` — analytics display
- `rankingBody` — ranking display
- `roadMapFrame` — map iframe
- `toastContainer` — notifications
- `themeToggle`, `refreshBtn`, `advancedToggle` — action buttons

### 5.4 JavaScript State

`app.js` maintains global state variables:
- `latestSnapshotPayload`, `latestStudyPayload`, `latestEdaPayload`, `latestLivePayload`, `latestSchedulerMonitorPayload`
- `alertThresholds` (persisted to `localStorage`)
- `activeTab`

Do NOT refactor to a state management library. Do NOT move state to sessionStorage or cookies.

### 5.5 Charts

- **Holdout Chart** (`holdoutComparisonChart`): Rendered as inline SVG.
- **Trend Sparkline** (`edaTrendSparkline`): Rendered as inline SVG.
- **Heatmap** (`edaHeatmap`): Rendered on HTML Canvas.

Chart colors are derived from `getThemeColors()` which returns different palettes for light/dark mode. Do NOT import external charting libraries.

---

## 6. PYTHON / BACKEND RULES

### 6.1 Dependencies

Only these packages are used (see `requirements.txt`):
- `streamlit`, `pandas`, `numpy`, `statsmodels`, `plotly`, `folium`
- `fastapi`, `uvicorn`, `openpyxl`

**Rules:**
- Do NOT add `scikit-learn`, `tensorflow`, `pytorch`, `pmdarima`, or `prophet`.
- Do NOT add `sqlalchemy` or any ORM — SQLite is accessed via raw `sqlite3`.
- If you must add a dependency, it MUST be added to `requirements.txt` with version pinning.

### 6.2 Utils Module Structure

Each file in `utils/` has a specific responsibility:

| File | Responsibility |
|------|---------------|
| `research_data.py` | Load/parse CSV data, build snapshots |
| `research_models.py` | ARIMA modeling, grid search, diagnostics |
| `research_exports.py` | Generate export files (CSV, Markdown) |
| `eda_data.py` | Exploratory data analysis calculations |
| `city_map.py` | Folium map generation |
| `road_geometry.py` | Road centerline/polyline management |
| `live_traffic.py` | External provider API integration (TomTom, HERE) |
| `live_snapshot.py` | Live snapshot frame building |
| `live_history.py` | SQLite live history storage/retrieval |
| `live_monitor.py` | Scheduler monitoring |
| `api_contracts.py` | Pydantic response models |
| `env_loader.py` | Environment variable loading |
| `workbook_importer.py` | Excel workbook importing |
| `forecasting.py` | Forecasting utilities |

**Rules:**
- Do NOT merge these files or move functions between files without clear reason.
- Do NOT rename these files — `api.py` imports them by name.
- New utility functions should go into the **most appropriate existing file**, not a new file.

---

## 7. ENVIRONMENT & DEPLOYMENT

### 7.1 Virtual Environment

- Python virtual environment is in `.venv/` (standard `venv`).
- Do NOT switch to conda, poetry, or pipenv.
- Activate with: `.\.venv\Scripts\Activate.ps1` (Windows PowerShell)

### 7.2 Running Locally

```powershell
# Start both servers
.\scripts\start_hybrid_stack.ps1

# Or start individually:
.\.venv\Scripts\python.exe -m uvicorn api:app --host 0.0.0.0 --port 8000 --reload
.\.venv\Scripts\python.exe -m streamlit run app.py --server.port 8501
```

### 7.3 Environment Variables

- Stored in `.env` (not committed to git).
- Template provided in `.env.example` and `live_provider.env.example`.
- Loaded by `utils/env_loader.py` using `load_local_env()`.
- Do NOT hardcode API keys or secrets in source code.

---

## 8. CODING CONVENTIONS

### 8.1 Python

- Use **type hints** for function signatures.
- Use `from __future__ import annotations` at the top of files.
- Use `pathlib.Path` for file paths, not `os.path`.
- Error responses use `HTTPException` with status codes 400 (bad request) or 404 (not found).
- Use descriptive Indonesian or English variable names — do NOT force translation.

### 8.2 JavaScript

- Use `const` and `let` — no `var`.
- Use `async/await` for API calls, wrapped in `try/catch`.
- Toast notifications for user-facing errors (`showToast(msg, 'error')`).
- Use template literals for HTML generation.
- Section headers use: `// ═══════════════════════════════════════`

### 8.3 CSS

- All values reference CSS custom properties (`var(--token)`).
- BEM-like flat class naming (e.g., `.kpi-card`, `.card-header`, `.alert-item`).
- Responsive breakpoints: 1180px, 1024px, 900px, 768px, 640px, 520px.
- Animations: `fadeInUp`, `shimmer`, `slideInRight`, `pulse-dot`.

---

## 9. WHAT NOT TO DO (EXPLICIT PROHIBITIONS)

1. ❌ Do NOT suggest replacing ARIMA with machine learning / deep learning models.
2. ❌ Do NOT add React, Vue, Angular, Svelte, or any JS framework.
3. ❌ Do NOT add Tailwind, Bootstrap, or any CSS framework.
4. ❌ Do NOT add npm/node_modules/package.json.
5. ❌ Do NOT split `api.py` into multiple router files.
6. ❌ Do NOT split `app.js` into multiple JS modules.
7. ❌ Do NOT rename the traffic status categories (Lancar, Padat, Macet).
8. ❌ Do NOT change the 80/20 train-test split ratio.
9. ❌ Do NOT remove any of the 4 error metrics (MAE, MSE, RMSE, MAPE).
10. ❌ Do NOT remove ADF or Ljung-Box diagnostic tests.
11. ❌ Do NOT change the minimum 72-point threshold for ARIMA.
12. ❌ Do NOT delete the `docs/` directory or modify PRD documents.
13. ❌ Do NOT change API endpoint paths or response field names.
14. ❌ Do NOT rename DOM element IDs that `app.js` depends on.
15. ❌ Do NOT remove the legacy `compact_dashboard.html`.
