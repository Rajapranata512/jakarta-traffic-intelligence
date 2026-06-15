# Research to Code Mapping

This table maps the methodology steps outlined in the research PDF to the actual implementation within the codebase.

| Research Component | Explanation from PDF | Related Code File | Implementation Status | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Data Collection** | Downloading dataset, validating quality and consistency. | `utils/research_data.py` | Implemented | Uses `load_dataset()` and caching mechanisms. |
| **Preprocessing** | Formatting to time-series, timestamp indexing, interpolating missing data, aggregating per hour. | `utils/research_models.py` | Implemented | `y.asfreq("h").interpolate().dropna()` |
| **Exploratory Data Analysis (EDA)** | Time-series plots, correlation analysis, identifying trends. | `utils/eda_data.py`, `app.py` | Implemented | `generate_eda_payload()` creates correlation matrices. |
| **Stationarity Test** | Augmented Dickey-Fuller (ADF) Test. | `utils/research_models.py` | Implemented | Function `suggest_arima_search_bounds()`. |
| **ACF / PACF** | Identification of ARIMA orders. | `utils/research_models.py` | Implemented | Returns arrays for frontend visualization. |
| **ARIMA Estimation** | Fitting the ARIMA model. | `utils/research_models.py` | Implemented | Uses `statsmodels.tsa.ARIMA`. |
| **Residual Diagnostics**| Ljung-Box Test. | `utils/research_models.py` | Implemented | Computed on model residuals. |
| **Model Validation** | 80:20 Split, RMSE, MAE, MAPE. | `utils/research_models.py` | Implemented | Evaluated against the test split. |
| **Interactive Map** | Map interface using Leaflet.js / Mapbox. | `utils/city_map.py` | Implemented | Uses `folium` (which generates Leaflet.js maps). |
| **Real-time Prediction** | Auto-refresh/live data updates every 15 mins or 1 hr. | `utils/live_history.py`, Schedulers | Implemented | PowerShell script runs periodic snapshot collections. |
