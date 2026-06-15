from __future__ import annotations

import math
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tools.sm_exceptions import ConvergenceWarning, ValueWarning
from statsmodels.stats.diagnostic import acorr_ljungbox
from statsmodels.tsa.stattools import acf, adfuller, pacf

from utils.forecasting import auto_arima_like, forecast_with_ci


def suggest_arima_search_bounds(series: pd.Series) -> dict[str, object]:
    y = pd.Series(series, dtype="float64").dropna()
    if isinstance(series.index, pd.DatetimeIndex):
        y.index = pd.DatetimeIndex(series.index)
        y = y.sort_index().asfreq("h")
        y = y.interpolate(limit_direction="both").dropna()

    observations = int(len(y))
    pmax = 2
    qmax = 2
    if observations >= 24 * 21:
        pmax = 3
        qmax = 3

    try:
        adf_pvalue = float(adfuller(y)[1])
    except Exception:
        adf_pvalue = math.nan

    diff1_pvalue = math.nan
    diff1 = y.diff().dropna()
    if len(diff1) >= 24:
        try:
            diff1_pvalue = float(adfuller(diff1)[1])
        except Exception:
            diff1_pvalue = math.nan

    if not math.isnan(adf_pvalue) and adf_pvalue <= 0.05:
        dmax = 1
        rationale = "Deret target sudah relatif stasioner, sehingga pencarian differencing dibatasi sampai d=1."
    elif not math.isnan(diff1_pvalue) and diff1_pvalue <= 0.05:
        dmax = 1
        rationale = "Satu kali differencing sudah cukup untuk menstabilkan deret, sehingga d otomatis dibatasi sampai 1."
    else:
        dmax = 2 if observations >= 24 * 7 else 1
        rationale = "Deret belum menunjukkan stasioneritas yang cukup kuat, sehingga pencarian differencing diperluas otomatis."

    return {
        "pmax": int(pmax),
        "dmax": int(dmax),
        "qmax": int(qmax),
        "observations": observations,
        "adf_pvalue": adf_pvalue,
        "diff1_adf_pvalue": diff1_pvalue,
        "rationale": rationale,
    }


def run_arima_study(
    timestamps: tuple[str, ...],
    values: tuple[float, ...],
    horizon: int,
    pmax: int,
    dmax: int,
    qmax: int,
) -> dict[str, object]:
    y = pd.Series(list(values), index=pd.to_datetime(list(timestamps)), dtype="float64")
    y = y.sort_index().asfreq("h")
    y = y.interpolate(limit_direction="both").dropna()
    search_bounds = {
        "pmax": int(pmax),
        "dmax": int(dmax),
        "qmax": int(qmax),
    }
    if len(y) < 72:
        return {"error": "Minimal 72 titik data dibutuhkan untuk validasi 80:20 dan diagnostik model."}

    split_idx = int(len(y) * 0.8)
    split_idx = max(split_idx, 48)
    split_idx = min(split_idx, len(y) - 1)

    y_train = y.iloc[:split_idx]
    y_test = y.iloc[split_idx:]
    if len(y_test) < 12:
        return {"error": "Data uji terlalu pendek setelah split 80:20. Gunakan ruas dengan data lebih panjang."}

    try:
        res_train, order, aic = auto_arima_like(
            y_train,
            p_range=(0, pmax + 1),
            d_range=(0, dmax + 1),
            q_range=(0, qmax + 1),
        )
    except Exception as exc:
        return {"error": f"Gagal memilih orde ARIMA: {exc}"}

    pred = res_train.forecast(steps=len(y_test))
    pred.index = y_test.index
    errors = y_test.values - pred.values

    mae = float(np.mean(np.abs(errors)))
    mse = float(np.mean(errors**2))
    rmse = float(np.sqrt(mse))
    mape = float(np.mean(np.abs(errors / np.maximum(y_test.values, 1e-9))) * 100.0)

    try:
        adf_stat, adf_p, _, _, _, _ = adfuller(y)
    except Exception:
        adf_stat, adf_p = math.nan, math.nan

    residuals = pd.Series(res_train.resid).dropna()
    lb_lag = min(24, max(1, len(residuals) // 5))
    try:
        lb_df = acorr_ljungbox(residuals, lags=[lb_lag], return_df=True)
        lb_pvalue = float(lb_df["lb_pvalue"].iloc[0])
    except Exception:
        lb_pvalue = math.nan

    lags = min(24, max(4, len(y) // 8))
    acf_vals = acf(y, nlags=lags, fft=True)
    pacf_lags = min(lags, max(2, len(y) // 2 - 1))
    pacf_vals = pacf(y, nlags=pacf_lags, method="ywm")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", category=ValueWarning)
            warnings.simplefilter("ignore", category=ConvergenceWarning)
            model_full = sm.tsa.ARIMA(
                y,
                order=order,
                enforce_stationarity=False,
                enforce_invertibility=False,
            )
            res_full = model_full.fit()
        fc, ci = forecast_with_ci(res_full, steps=horizon, alpha=0.05)
        future_idx = pd.date_range(
            y.index.max() + pd.Timedelta(hours=1),
            periods=horizon,
            freq="h",
        )
        forecast_df = pd.DataFrame(
            {
                "datetime": future_idx,
                "forecast": fc.values,
                "ci_lower": ci.iloc[:, 0].values,
                "ci_upper": ci.iloc[:, 1].values,
            }
        )
    except Exception as exc:
        return {"error": f"Gagal fit model penuh untuk forecast: {exc}"}

    return {
        "order": order,
        "aic": float(aic),
        "adf_stat": float(adf_stat) if not math.isnan(adf_stat) else math.nan,
        "adf_pvalue": float(adf_p) if not math.isnan(adf_p) else math.nan,
        "ljungbox_pvalue": lb_pvalue,
        "train_size": int(len(y_train)),
        "test_size": int(len(y_test)),
        "search_bounds": search_bounds,
        "metrics": {
            "mae": mae,
            "mse": mse,
            "rmse": rmse,
            "mape": mape,
        },
        "series": pd.DataFrame({"datetime": y.index, "actual": y.values}),
        "test_predictions": pd.DataFrame(
            {
                "datetime": y_test.index,
                "actual": y_test.values,
                "predicted": pred.values,
            }
        ),
        "forecast": forecast_df,
        "residuals": pd.DataFrame(
            {"step": np.arange(len(residuals)), "residual": residuals.values}
        ),
        "acf": pd.DataFrame({"lag": np.arange(len(acf_vals)), "value": acf_vals}),
        "pacf": pd.DataFrame({"lag": np.arange(len(pacf_vals)), "value": pacf_vals}),
    }
