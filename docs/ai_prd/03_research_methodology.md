# AI Agent Context: Research Methodology

## 1. Congestion Index Formulation
The system calculates a "Congestion Score" (0-100) based on two primary components:
1.  **Volume relative to baseline:** An increase in `VOL_SMP` compared to the road's historical baseline.
2.  **Speed relative to baseline:** A decrease in `AVG_SPD` compared to the road's historical baseline.

The score maps to categorical statuses:
- `Lancar` (Clear)
- `Padat` (Heavy)
- `Macet` (Congested)

## 2. Statistical Modeling (ARIMA)
This project strictly relies on univariate statistical modeling, avoiding complex neural networks.
- **Model:** ARIMA (Auto Regressive Integrated Moving Average).
- **Scope:** Modeling is done on a per-road and per-direction basis.
- **Workflow:**
  1. Split time-series data into 80% train and 20% test sets.
  2. Perform a small grid search on the train set to find the optimal `(p, d, q)` orders.
  3. Predict the test set to evaluate accuracy.
  4. Refit the model on the entire dataset to forecast the requested horizon.

## 3. Evaluation Metrics & Diagnostics
To ensure the statistical validity of the model, the system calculates and logs:
- **Error Metrics:** `MAE`, `MSE`, `RMSE`, `MAPE`.
- **Diagnostics:** 
  - `ADF (Augmented Dickey-Fuller) test` for stationarity.
  - `Ljung-Box test` for residual autocorrelation.
  - ACF and PACF plots (in the Streamlit dashboard).

## 4. Data Preprocessing
- **Interpolation:** Missing values in the hourly series are interpolated in a limited manner to maintain series continuity for the ARIMA model.
- **Geometry:** Road names are normalized and joined with spatial street centerlines/polylines so they map accurately as corridors, not just isolated points.
