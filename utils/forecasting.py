import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tools.sm_exceptions import ConvergenceWarning, ValueWarning

def auto_arima_like(
    y: pd.Series,
    p_range=(0, 4),
    d_range=(0, 2),
    q_range=(0, 4),
    enforce_stationarity=False,
    enforce_invertibility=False,
):
    """
    Grid-search kecil ala auto_arima untuk ARIMA non-musiman.
    Return: (fitted_result, best_order, best_aic)

    Catatan:
    - Fungsi ini dipakai untuk memilih (p,d,q) terbaik berbasis AIC.
    - Dipanggil sekali di data train (holdout), bukan di full data lagi,
      supaya komputasi lebih ringan.
    """
    if not isinstance(y, pd.Series):
        y = pd.Series(y)
    y = y.astype(float).dropna()
    if isinstance(y.index, pd.DatetimeIndex):
        y = y.sort_index().asfreq("h")
        y = y.interpolate(limit_direction="both").dropna()

    best_aic = np.inf
    best_order = None
    best_res = None

    for p in range(*p_range):
        for d in range(*d_range):
            for q in range(*q_range):
                try:
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore", category=ValueWarning)
                        warnings.simplefilter("ignore", category=ConvergenceWarning)
                        model = sm.tsa.ARIMA(
                            y,
                            order=(p, d, q),
                            enforce_stationarity=enforce_stationarity,
                            enforce_invertibility=enforce_invertibility,
                        )
                        res = model.fit()
                    if res.aic < best_aic:
                        best_aic = res.aic
                        best_order = (p, d, q)
                        best_res = res
                except Exception:
                    continue

    if best_res is None:
        raise ValueError("Tidak ada kombinasi (p,d,q) yang berhasil di-fit.")
    return best_res, best_order, best_aic


def forecast_with_ci(res, steps=3, alpha=0.05):
    """Forecast dengan confidence interval dari objek ARIMA yang sudah di-fit."""
    fobj = res.get_forecast(steps=steps)
    mean = fobj.predicted_mean
    ci = fobj.conf_int(alpha=alpha)
    return mean, ci
