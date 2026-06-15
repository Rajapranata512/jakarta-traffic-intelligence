# utils/__init__.py
"""
Paket utilitas untuk aplikasi ARIMA.
Mengekspor fungsi utama dari utils.forecasting.
"""

from .forecasting import auto_arima_like, forecast_with_ci

__all__ = ["auto_arima_like", "forecast_with_ci"]
__version__ = "0.1.0"
