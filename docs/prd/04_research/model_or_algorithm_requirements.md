# Model and Algorithm Requirements

## Method Name
**ARIMA (Auto Regressive Integrated Moving Average)**

## Research Purpose
To predict short-term future traffic volume and congestion levels using historical time-series data, offering a computationally lighter alternative to deep learning models while maintaining high accuracy and stability.

## Input
- A univariate time-series array of traffic volume or speed (minimum length: 72 hourly data points).
- Pre-defined boundaries for parameter search (`pmax`, `dmax`, `qmax`).

## Processing Steps
Based on the implementation in `utils/research_models.py`:
1. **Stationarity Check (ADF Test):** Run the Augmented Dickey-Fuller test. If the p-value <= 0.05, the data is stationary, and differencing (`d`) is limited to 1. Otherwise, higher differencing is explored.
2. **Order Identification (ACF/PACF):** Calculate Autocorrelation and Partial Autocorrelation functions to evaluate potential `p` and `q` orders.
3. **Model Selection:** Automatically test combinations of (p, d, q) within bounds to minimize the AIC (Akaike Information Criterion).
4. **Parameter Estimation:** Fit the `statsmodels.tsa.ARIMA` model using the best-identified order.
5. **Residual Diagnostics (Ljung-Box Test):** Ensure residuals behave like white noise (no remaining autocorrelation).

## Evaluation Metrics
The model splits historical data 80:20 (Train/Test). The following metrics are calculated on the 20% test holdout:
- **RMSE** (Root Mean Squared Error)
- **MAE** (Mean Absolute Error)
- **MAPE** (Mean Absolute Percentage Error)

## Output
- Optimal (p, d, q) order.
- Point forecasts for the next `h` hours.
- 95% Confidence Intervals (`ci_lower`, `ci_upper`).
