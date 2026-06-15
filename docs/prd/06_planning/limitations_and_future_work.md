# Limitations and Future Work

## Current Limitations

### 1. Research / Methodological Limitations
- **Univariate Constraint:** The current ARIMA model only relies on historical values of a single variable (e.g., volume or speed). It does not natively incorporate external features like weather or holidays.
- **Linear Assumptions:** ARIMA assumes a linear relationship in time-series data. It may struggle to predict sudden, unprecedented traffic spikes (e.g., caused by an unannounced accident).
- **Short-Term Accuracy:** While highly accurate for the next 1-6 hours, accuracy significantly degrades for long-term forecasting (e.g., predicting 7 days ahead).

### 2. Technical Limitations
- **Local Caching:** The live data relies on a local SQLite file. This setup cannot be easily scaled across horizontally distributed backend servers.
- **Geocoding:** Map visualization relies on static `road_centerlines.json`. Unregistered roads in this file will default to straight lines or fail to render.

## Future Work

### 1. Advanced Modeling
- **SARIMA / SARIMAX:** Upgrade the methodology to include Seasonal ARIMA or incorporate exogenous variables (e.g., rainfall intensity) to improve peak-hour accuracy.
- **Hybrid Approaches:** If resource constraints allow, combine ARIMA with a lightweight Machine Learning model for error correction.

### 2. System Enhancements
- **Dockerization:** Package the hybrid stack into Docker containers for reliable cloud deployment (e.g., to AWS or DigitalOcean).
- **WebSockets:** Replace HTTP polling for live traffic with WebSockets to provide instant, seamless map updates for the end-user.
