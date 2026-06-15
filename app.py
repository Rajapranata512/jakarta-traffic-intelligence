from __future__ import annotations

import json
import math
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

import folium
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots
from streamlit.components.v1 import html

from utils.city_map import build_city_map as build_shared_city_map
from utils.env_loader import load_local_env
from utils.eda_data import (
    build_citywide_trend_frame,
    build_correlation_cells,
    build_descriptive_stats_frame,
    build_eda_quality_metrics,
    build_hourly_distribution_frame,
    build_weekday_hour_frame,
)
from utils.live_history import (
    collect_live_snapshot,
    default_live_history_db,
    load_latest_live_snapshot_rows,
    load_live_history_summary,
    load_live_road_history,
)
from utils.live_monitor import build_live_scheduler_monitor
from utils.live_snapshot import build_live_snapshot_frame
from utils.research_models import (
    run_arima_study as run_cached_arima_study,
    suggest_arima_search_bounds,
)
from utils.research_exports import export_bab4_tables
from utils.research_data import (
    build_city_snapshot,
    load_master_traffic,
    prepare_hourly_series,
    score_color,
    summarize_dataset,
)
from utils.live_traffic import fetch_live_overlay, provider_status


load_local_env()


st.set_page_config(page_title="Real-Time Traffic Congestion Web Mapping", layout="wide")

TARGET_OPTIONS = {
    "VOL_SMP": "vol_smp",
    "Jumlah Kendaraan": "vehicle_total",
}
DIRECTION_OPTIONS = ["BOTH", "INBOUND", "OUTBOUND"]
LIVE_PROVIDER_OPTIONS = ["OFF", "HERE", "TOMTOM"]
STATUS_ORDER = ["Macet", "Padat", "Lancar"]
AUTO_REFRESH_OPTIONS = {
    "5 minutes": 5,
    "15 minutes": 15,
    "60 minutes": 60,
}
EXPORT_DIR = Path("exports") / "latest"
LIVE_HISTORY_DB = default_live_history_db("data")
LIVE_HISTORY_LOG = Path("logs") / "live_snapshot_collection.log"
LIVE_TASK_NAME_DEFAULT = "JakartaTrafficLiveSnapshotCollection"
API_BASE_URL_DEFAULT = "http://127.0.0.1:8000"
EDA_CITY_LIMIT = 168


@st.cache_data(show_spinner=False)
def get_traffic_data() -> pd.DataFrame:
    return load_master_traffic("data")


@st.cache_data(show_spinner=False, ttl=60)
def get_live_history_summary_cached(provider_name: str, hours: int) -> dict[str, object]:
    return load_live_history_summary(LIVE_HISTORY_DB, provider=None if provider_name in {"ALL", "AUTO"} else provider_name, hours=hours)


@st.cache_data(show_spinner=False, ttl=60)
def get_latest_live_snapshot_rows_cached(provider_name: str) -> pd.DataFrame:
    return load_latest_live_snapshot_rows(
        LIVE_HISTORY_DB,
        provider=None if provider_name in {"ALL", "AUTO"} else provider_name,
        available_only=True,
    )


@st.cache_data(show_spinner=False, ttl=60)
def get_live_road_history_cached(road_name: str, provider_name: str, hours: int) -> pd.DataFrame:
    return load_live_road_history(
        LIVE_HISTORY_DB,
        road_name=road_name,
        provider=None if provider_name in {"ALL", "AUTO"} else provider_name,
        hours=hours,
    )


@st.cache_data(show_spinner=False, ttl=60)
def get_live_scheduler_monitor_cached(provider_name: str, hours: int) -> dict[str, object]:
    return build_live_scheduler_monitor(
        db_path=LIVE_HISTORY_DB,
        provider=None if provider_name in {"ALL", "AUTO"} else provider_name,
        hours=hours,
        recent_limit=6,
        log_path=LIVE_HISTORY_LOG,
        tail_lines=8,
        task_name=LIVE_TASK_NAME_DEFAULT,
    )


@st.cache_data(show_spinner=False)
def run_arima_study(
    timestamps: tuple[str, ...],
    values: tuple[float, ...],
    horizon: int,
    pmax: int,
    dmax: int,
    qmax: int,
) -> dict[str, object]:
    return run_cached_arima_study(timestamps, values, horizon, pmax, dmax, qmax)


def format_number(value: float, digits: int = 1) -> str:
    if pd.isna(value):
        return "-"
    return f"{value:,.{digits}f}"


def make_live_history_chart(history_df: pd.DataFrame, road_name: str) -> go.Figure:
    fig = go.Figure()
    if history_df.empty:
        fig.update_layout(
            title=f"Collected live history: {road_name}",
            template="plotly_white",
            xaxis_title="Snapshot time",
            yaxis_title="Speed (km/h)",
        )
        return fig

    work = history_df.sort_values("fetched_at").copy()
    fig.add_trace(
        go.Scatter(
            x=work["fetched_at"],
            y=work["live_speed"],
            mode="lines+markers",
            name="Live speed",
            line=dict(color="#d1495b", width=2),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=work["fetched_at"],
            y=work["free_flow_speed"],
            mode="lines",
            name="Free-flow speed",
            line=dict(color="#2f6690", width=2, dash="dash"),
        )
    )
    fig.update_layout(
        title=f"Collected live history: {road_name}",
        template="plotly_white",
        xaxis_title="Snapshot time",
        yaxis_title="Speed (km/h)",
        legend_title_text="Series",
        margin=dict(l=20, r=20, t=60, b=20),
    )
    return fig


def load_export_ranking(direction_mode: str, target_col: str) -> pd.DataFrame:
    export_path = EXPORT_DIR / f"road_metrics_{direction_mode.lower()}_{target_col}.csv"
    if not export_path.exists():
        return pd.DataFrame()
    return pd.read_csv(export_path) 


@st.cache_data(ttl=300, show_spinner=False)
def get_live_overlay_cached(provider_name: str, include_incidents: bool, rows: int, roads: int, date_end: str) -> dict[str, object]:
    del rows, roads, date_end
    return fetch_live_overlay(get_traffic_data(), provider=provider_name, include_incidents=include_incidents, force_refresh=False)


def serialize_datetime(value: object) -> str | None:
    timestamp = pd.to_datetime(value, errors="coerce")
    if pd.isna(timestamp):
        return None
    return timestamp.strftime("%Y-%m-%d %H:%M:%S")


def frame_to_records(frame: pd.DataFrame) -> list[dict[str, object]]:
    work = frame.copy()
    for column in work.columns:
        if pd.api.types.is_datetime64_any_dtype(work[column]) or column in {"datetime", "fetched_at"}:
            work[column] = work[column].map(serialize_datetime)
    work = work.where(pd.notna(work), None)
    return work.to_dict(orient="records")


def records_to_frame(records: list[dict[str, object]], datetime_cols: tuple[str, ...] = ()) -> pd.DataFrame:
    frame = pd.DataFrame(records or [])
    for column in datetime_cols:
        if column in frame.columns:
            frame[column] = pd.to_datetime(frame[column], errors="coerce")
    return frame


def prepare_selected_series_for_eda(traffic_df: pd.DataFrame, road_name: str, direction_mode: str) -> pd.DataFrame:
    series_df = prepare_hourly_series(traffic_df, road_name, direction_mode=direction_mode)
    if series_df.empty:
        return series_df
    series_df = series_df.set_index("datetime").asfreq("h")
    value_cols = [col for col in ["vehicle_total", "vol_smp", "avg_speed"] if col in series_df.columns]
    if value_cols:
        series_df[value_cols] = series_df[value_cols].interpolate(limit_direction="both")
    return series_df.reset_index()


def build_local_eda_payload(
    traffic_df: pd.DataFrame,
    road_name: str,
    direction_mode: str,
    target_col: str,
    city_limit: int,
) -> dict[str, object]:
    dataset_info = summarize_dataset(traffic_df)
    selected_series = prepare_selected_series_for_eda(traffic_df, road_name, direction_mode)
    notes: list[str] = []
    if selected_series.empty:
        notes.append("Ruas atau arah terpilih tidak memiliki seri waktu yang cukup untuk panel EDA per ruas.")

    return {
        "dataset": {
            "rows": dataset_info["rows"],
            "roads": dataset_info["roads"],
            "directions": dataset_info["directions"],
            "date_start": str(dataset_info["date_start"]),
            "date_end": str(dataset_info["date_end"]),
            "coord_missing": dataset_info["coord_missing"],
        },
        "quality_metrics": build_eda_quality_metrics(traffic_df, selected_series),
        "citywide_trend": frame_to_records(build_citywide_trend_frame(traffic_df).tail(city_limit).reset_index(drop=True)),
        "correlation": frame_to_records(build_correlation_cells(traffic_df[["vehicle_total", "vol_smp", "avg_speed"]])),
        "selected_series": {
            "road_name": road_name,
            "direction": direction_mode,
            "target": target_col,
            "points": int(len(selected_series)),
        },
        "weekday_hour": frame_to_records(build_weekday_hour_frame(selected_series, target_col)),
        "hourly_distribution": frame_to_records(build_hourly_distribution_frame(selected_series, target_col)),
        "descriptive_stats": frame_to_records(build_descriptive_stats_frame(selected_series)),
        "notes": notes,
    }


@st.cache_data(ttl=60, show_spinner=False)
def get_eda_compact_api_cached(
    api_base_url: str,
    road_name: str,
    direction_mode: str,
    target_col: str,
    city_limit: int,
) -> dict[str, object]:
    params = urlencode(
        {
            "road_name": road_name,
            "direction": direction_mode,
            "target": target_col,
            "city_limit": int(city_limit),
        }
    )
    url = f"{api_base_url.rstrip('/')}/v1/eda/compact?{params}"
    with urlopen(url, timeout=5) as response:
        return json.loads(response.read().decode("utf-8"))


def make_correlation_heatmap_from_cells(cells_df: pd.DataFrame, title: str) -> go.Figure:
    if cells_df.empty:
        fig = go.Figure()
        fig.update_layout(height=320, margin=dict(l=20, r=20, t=40, b=20), title=title)
        return fig
    pivot = cells_df.pivot(index="y", columns="x", values="value")
    fig = go.Figure(
        go.Heatmap(
            z=pivot.values,
            x=pivot.columns.tolist(),
            y=pivot.index.tolist(),
            colorscale="RdBu",
            zmid=0.0,
            text=np.round(pivot.values, 2),
            texttemplate="%{text}",
        )
    )
    fig.update_layout(height=320, margin=dict(l=20, r=20, t=40, b=20), title=title)
    return fig


def make_weekday_hour_heatmap_from_cells(cells_df: pd.DataFrame, title: str, target_col: str) -> go.Figure:
    weekday_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    if cells_df.empty:
        fig = go.Figure()
        fig.update_layout(height=360, margin=dict(l=20, r=20, t=40, b=20), title=title)
        return fig
    pivot = cells_df.pivot(index="weekday", columns="hour", values="value").reindex(weekday_order)
    hour_labels = [f"{int(hour):02d}:00" for hour in pivot.columns.tolist()]
    fig = go.Figure(
        go.Heatmap(
            z=pivot.values,
            x=hour_labels,
            y=pivot.index.tolist(),
            colorscale="YlOrRd",
            colorbar_title=target_col,
        )
    )
    fig.update_layout(height=360, margin=dict(l=20, r=20, t=40, b=20), title=title)
    return fig


def make_hourly_distribution_summary_chart(dist_df: pd.DataFrame, title: str, target_col: str) -> go.Figure:
    fig = go.Figure()
    if dist_df.empty:
        fig.update_layout(height=360, margin=dict(l=10, r=10, t=40, b=20), title=title, xaxis_title="Hour")
        return fig
    work = dist_df.sort_values("hour").copy()
    hours = [f"{int(hour):02d}:00" for hour in work["hour"].tolist()]
    fig.add_trace(go.Scatter(x=hours, y=work["max"], mode="lines", name="Max", line=dict(color="#cbd5e0", width=1)))
    fig.add_trace(
        go.Scatter(
            x=hours,
            y=work["q3"],
            mode="lines",
            name="Q3",
            line=dict(color="#90cdf4", width=1),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=hours,
            y=work["q1"],
            mode="lines",
            name="Q1",
            line=dict(color="#90cdf4", width=1),
            fill="tonexty",
            fillcolor="rgba(43, 108, 176, 0.18)",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=hours,
            y=work["median"],
            mode="lines+markers",
            name="Median",
            line=dict(color="#1a365d", width=2),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=hours,
            y=work["mean"],
            mode="lines",
            name="Mean",
            line=dict(color="#dd6b20", width=2, dash="dash"),
        )
    )
    fig.add_trace(go.Scatter(x=hours, y=work["min"], mode="lines", name="Min", line=dict(color="#cbd5e0", width=1)))
    fig.update_layout(
        height=360,
        margin=dict(l=10, r=10, t=40, b=20),
        title=title,
        xaxis_title="Hour",
        yaxis_title=target_col,
        legend_title_text="Summary",
    )
    return fig


def make_citywide_trend_chart(traffic_df: pd.DataFrame) -> go.Figure:
    required_cols = {"datetime", "vehicle_total", "vol_smp", "avg_speed"}
    if traffic_df.empty or not required_cols.issubset(set(traffic_df.columns)):
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.update_layout(height=360, margin=dict(l=10, r=10, t=30, b=20), xaxis_title="Datetime")
        fig.update_yaxes(title_text="Vehicle total", secondary_y=False)
        fig.update_yaxes(title_text="Avg speed (km/h)", secondary_y=True)
        return fig
    city_df = (
        traffic_df.groupby("datetime", as_index=False)
        .agg(vehicle_total=("vehicle_total", "sum"), vol_smp=("vol_smp", "sum"), avg_speed=("avg_speed", "mean"))
        .sort_values("datetime")
    )
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Scatter(
            x=city_df["datetime"],
            y=city_df["vehicle_total"],
            name="Vehicle total",
            mode="lines",
            line=dict(color="#1a365d", width=2),
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=city_df["datetime"],
            y=city_df["avg_speed"],
            name="Avg speed",
            mode="lines",
            line=dict(color="#dd6b20", width=2),
        ),
        secondary_y=True,
    )
    fig.update_layout(height=360, margin=dict(l=10, r=10, t=30, b=20), xaxis_title="Datetime")
    fig.update_yaxes(title_text="Vehicle total", secondary_y=False)
    fig.update_yaxes(title_text="Avg speed (km/h)", secondary_y=True)
    return fig


def make_correlation_heatmap(frame: pd.DataFrame, title: str) -> go.Figure:
    numeric_cols = [col for col in ["vehicle_total", "vol_smp", "avg_speed"] if col in frame.columns]
    corr = frame[numeric_cols].corr(numeric_only=True).fillna(0.0)
    fig = go.Figure(
        go.Heatmap(
            z=corr.values,
            x=corr.columns.tolist(),
            y=corr.index.tolist(),
            colorscale="RdBu",
            zmid=0.0,
            text=np.round(corr.values, 2),
            texttemplate="%{text}",
        )
    )
    fig.update_layout(height=320, margin=dict(l=20, r=20, t=40, b=20), title=title)
    return fig


def make_weekday_hour_heatmap(series_df: pd.DataFrame, target_col: str, title: str) -> go.Figure:
    weekday_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    work = series_df.copy()
    work["weekday"] = work["datetime"].dt.day_name()
    work["hour"] = work["datetime"].dt.hour
    pivot = work.pivot_table(index="weekday", columns="hour", values=target_col, aggfunc="mean").reindex(weekday_order)
    fig = go.Figure(
        go.Heatmap(
            z=pivot.values,
            x=[f"{int(hour):02d}:00" for hour in pivot.columns.tolist()],
            y=pivot.index.tolist(),
            colorscale="YlOrRd",
            colorbar_title=target_col,
        )
    )
    fig.update_layout(height=360, margin=dict(l=20, r=20, t=40, b=20), title=title)
    return fig


def make_hourly_box_chart(series_df: pd.DataFrame, target_col: str, title: str) -> go.Figure:
    work = series_df.copy()
    work["hour"] = work["datetime"].dt.hour
    fig = go.Figure()
    for hour in sorted(work["hour"].dropna().unique().tolist()):
        hour_df = work[work["hour"] == hour]
        fig.add_trace(
            go.Box(
                y=hour_df[target_col],
                name=f"{int(hour):02d}",
                boxpoints=False,
                marker_color="#2b6cb0",
                line=dict(width=1),
            )
        )
    fig.update_layout(height=360, margin=dict(l=10, r=10, t=40, b=20), title=title, xaxis_title="Hour")
    return fig


def inject_auto_refresh(interval_ms: int) -> None:
    html(
        f"""
        <script>
        const interval = {interval_ms};
        const now = Date.now();
        const next = Math.ceil(now / interval) * interval;
        const delay = Math.max(1000, next - now + 1000);
        window.setTimeout(function() {{
            window.parent.location.reload();
        }}, delay);
        </script>
        """,
        height=0,
    )


def build_city_map(
    snapshot: pd.DataFrame,
    live_overlay: dict[str, object] | None = None,
    focus_road: str | None = None,
) -> folium.Map:
    return build_shared_city_map(snapshot, live_overlay=live_overlay, focus_road=focus_road, data_dir=Path("data"))


def make_status_bar(snapshot: pd.DataFrame) -> go.Figure:
    counts = (
        snapshot["status"].value_counts().reindex(STATUS_ORDER, fill_value=0).reset_index()
    )
    counts.columns = ["status", "count"]
    fig = go.Figure(
        go.Bar(
            x=counts["status"],
            y=counts["count"],
            marker_color=[score_color(status) for status in counts["status"]],
        )
    )
    fig.update_layout(height=320, margin=dict(l=10, r=10, t=20, b=20), xaxis_title="Status", yaxis_title="Jumlah ruas")
    return fig


def make_profile_chart(series_df: pd.DataFrame, target_col: str) -> go.Figure:
    hourly = series_df.copy()
    hourly["hour"] = hourly["datetime"].dt.hour
    profile = hourly.groupby("hour", as_index=False).agg(target=(target_col, "mean"), speed=("avg_speed", "mean"))
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(x=profile["hour"], y=profile["target"], name="Rata-rata target", marker_color="#2b6cb0"),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(x=profile["hour"], y=profile["speed"], name="Rata-rata speed", mode="lines+markers", line=dict(color="#dd6b20")),
        secondary_y=True,
    )
    fig.update_layout(height=360, margin=dict(l=10, r=10, t=30, b=20), xaxis_title="Jam")
    fig.update_yaxes(title_text="Target", secondary_y=False)
    fig.update_yaxes(title_text="Avg speed (km/h)", secondary_y=True)
    return fig


def make_history_chart(series_df: pd.DataFrame, target_col: str, target_label: str) -> go.Figure:
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Scatter(
            x=series_df["datetime"],
            y=series_df[target_col],
            name=target_label,
            mode="lines",
            line=dict(color="#1a365d"),
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=series_df["datetime"],
            y=series_df["avg_speed"],
            name="Avg speed",
            mode="lines",
            line=dict(color="#dd6b20"),
        ),
        secondary_y=True,
    )
    fig.update_layout(height=400, margin=dict(l=10, r=10, t=30, b=20), xaxis_title="Waktu")
    fig.update_yaxes(title_text=target_label, secondary_y=False)
    fig.update_yaxes(title_text="Avg speed (km/h)", secondary_y=True)
    return fig


def make_forecast_chart(study: dict[str, object], target_label: str) -> go.Figure:
    actual_df = study["series"]
    forecast_df = study["forecast"]
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=actual_df["datetime"],
            y=actual_df["actual"],
            name=f"Actual {target_label}",
            mode="lines",
            line=dict(color="#1a365d"),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=forecast_df["datetime"],
            y=forecast_df["forecast"],
            name="Forecast",
            mode="lines",
            line=dict(color="#c53030"),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=np.concatenate([forecast_df["datetime"], forecast_df["datetime"][::-1]]),
            y=np.concatenate([forecast_df["ci_lower"], forecast_df["ci_upper"][::-1]]),
            fill="toself",
            line=dict(width=0),
            opacity=0.2,
            name="95% CI",
        )
    )
    fig.update_layout(height=400, margin=dict(l=10, r=10, t=30, b=20), xaxis_title="Waktu")
    return fig


def make_holdout_chart(study: dict[str, object], target_label: str) -> go.Figure:
    holdout_df = study["test_predictions"]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=holdout_df["datetime"], y=holdout_df["actual"], name="Actual", mode="lines", line=dict(color="#1a365d")))
    fig.add_trace(go.Scatter(x=holdout_df["datetime"], y=holdout_df["predicted"], name="Predicted", mode="lines", line=dict(color="#2f855a")))
    fig.update_layout(height=340, margin=dict(l=10, r=10, t=25, b=20), xaxis_title="Waktu", yaxis_title=target_label)
    return fig


def make_lag_chart(df: pd.DataFrame, title: str) -> go.Figure:
    fig = go.Figure(go.Bar(x=df["lag"], y=df["value"], marker_color="#2b6cb0"))
    fig.add_hline(y=0.0, line_width=1, line_color="#4a5568")
    fig.update_layout(height=320, margin=dict(l=10, r=10, t=35, b=20), title=title, xaxis_title="Lag")
    return fig


def make_residual_chart(df: pd.DataFrame) -> go.Figure:
    fig = go.Figure(go.Scatter(x=df["step"], y=df["residual"], mode="lines", line=dict(color="#805ad5"), name="Residual"))
    fig.add_hline(y=0.0, line_width=1, line_color="#4a5568")
    fig.update_layout(height=320, margin=dict(l=10, r=10, t=25, b=20), xaxis_title="Urutan residual", yaxis_title="Residual")
    return fig


traffic = get_traffic_data()
summary = summarize_dataset(traffic)
latest_time = traffic["datetime"].max()
road_options = sorted(traffic["road_name"].unique().tolist())

st.sidebar.title("Research Controls")
st.sidebar.caption("Dashboard ini menggabungkan dataset lalu lintas per jam untuk pemodelan ARIMA dan snapshot live periodik untuk real-time web mapping.")
st.sidebar.write(f"Latest available data: {latest_time:%Y-%m-%d %H:%M}")
if st.sidebar.button("Reload cached data"):
    st.cache_data.clear()
    st.rerun()
auto_refresh_enabled = st.sidebar.toggle("Auto refresh dashboard", value=True)
auto_refresh_label = st.sidebar.selectbox("Auto refresh interval", list(AUTO_REFRESH_OPTIONS.keys()), index=0, disabled=not auto_refresh_enabled)
auto_refresh_minutes = AUTO_REFRESH_OPTIONS[auto_refresh_label]
if auto_refresh_enabled:
    inject_auto_refresh(auto_refresh_minutes * 60 * 1000)
    st.sidebar.caption(f"Halaman akan refresh otomatis setiap {auto_refresh_minutes} menit.")

live_status = provider_status()
default_live_provider = live_status["default_provider"] if live_status["default_provider"] in LIVE_PROVIDER_OPTIONS else "OFF"
st.sidebar.subheader("Live Overlay")
st.sidebar.caption(
    "Mode hybrid: dataset skripsi tetap menjadi sumber analisis utama, sedangkan overlay live dipakai untuk pembacaan kondisi eksternal terbaru."
)
live_provider = st.sidebar.selectbox(
    "External live provider",
    LIVE_PROVIDER_OPTIONS,
    index=LIVE_PROVIDER_OPTIONS.index(default_live_provider),
)
live_include_incidents = st.sidebar.checkbox("Include incidents", value=True)
live_history_hours = st.sidebar.selectbox("Live history window", [6, 12, 24, 48, 72], index=2)
st.sidebar.caption(
    f"HERE key: {'available' if live_status['providers']['HERE'] else 'missing'} | "
    f"TomTom key: {'available' if live_status['providers']['TOMTOM'] else 'missing'}"
)
live_force_refresh = st.sidebar.button("Refresh live overlay")
store_live_snapshot_now = st.sidebar.button("Store live snapshot now")

store_live_result = None
if store_live_snapshot_now:
    store_provider = live_provider if live_provider != "OFF" else default_live_provider
    if store_provider == "OFF":
        st.sidebar.warning("Pilih provider live yang aktif sebelum menyimpan snapshot.")
    else:
        collection = collect_live_snapshot(
            data_dir="data",
            db_path=LIVE_HISTORY_DB,
            provider=store_provider,
            include_incidents=live_include_incidents,
            force_refresh=True,
        )
        store_live_result = collection["stored"]
        get_live_history_summary_cached.clear()
        get_latest_live_snapshot_rows_cached.clear()
        get_live_road_history_cached.clear()
        get_live_scheduler_monitor_cached.clear()
        st.sidebar.success(
            f"Snapshot live tersimpan: #{store_live_result['snapshot_id']} "
            f"({store_live_result['road_match_count']} ruas)"
        )

history_provider = live_provider if live_provider != "OFF" else "AUTO"
live_collection_summary = get_live_history_summary_cached(history_provider, live_history_hours)
latest_collected_live = get_latest_live_snapshot_rows_cached(history_provider)
live_scheduler_monitor = get_live_scheduler_monitor_cached(history_provider, live_history_hours)
live_snapshot, live_snapshot_time, live_snapshot_provider = build_live_snapshot_frame(latest_collected_live, traffic)
live_snapshot_provider = live_snapshot_provider or "-"

snapshot_source_options = ["Latest collected live", "Research dataset"] if not live_snapshot.empty else ["Research dataset"]
snapshot_source = st.sidebar.radio("City snapshot source", snapshot_source_options, index=0, horizontal=False)
use_live_snapshot = snapshot_source == "Latest collected live" and not live_snapshot.empty
if use_live_snapshot and live_snapshot_time is not None and not pd.isna(live_snapshot_time):
    st.sidebar.caption(
        f"Snapshot kota default memakai live collection terakhir: {live_snapshot_time:%Y-%m-%d %H:%M} "
        f"({live_snapshot_provider})."
    )
    st.sidebar.caption("Kontrol tanggal dan jam historis dinonaktifkan sampai sumber snapshot diganti ke Research dataset.")
elif use_live_snapshot:
    st.sidebar.caption("Snapshot kota default memakai latest collected live snapshot.")
else:
    st.sidebar.caption("Snapshot kota memakai dataset penelitian; pilih tanggal dan jam historis di bawah.")

available_dates = sorted(pd.Series(traffic["date"].unique()).tolist())
default_date = latest_time.date()
selected_date = st.sidebar.date_input(
    "Snapshot date",
    value=default_date,
    min_value=min(available_dates),
    max_value=max(available_dates),
    disabled=use_live_snapshot,
)

selected_day = traffic[traffic["date"] == selected_date]
if selected_day.empty:
    selected_day = traffic[traffic["date"] == default_date]
    selected_date = default_date

available_hours = sorted(selected_day["datetime"].dt.strftime("%H:%M").unique().tolist())
default_hour = latest_time.strftime("%H:%M") if selected_date == default_date else available_hours[-1]
if default_hour not in available_hours:
    default_hour = available_hours[-1]
selected_hour = st.sidebar.selectbox(
    "Snapshot hour",
    available_hours,
    index=available_hours.index(default_hour),
    disabled=use_live_snapshot,
)
overview_direction = st.sidebar.radio("Dashboard direction", DIRECTION_OPTIONS, index=0, horizontal=False)
if use_live_snapshot:
    st.sidebar.caption("Arah dashboard tetap dipakai untuk analisis historis, forecast, dan export. Snapshot live sendiri tidak dipisah per arah.")

selected_road = st.sidebar.selectbox("Detail road", road_options, index=road_options.index("Antasari") if "Antasari" in road_options else 0)
detail_direction = st.sidebar.radio("Detail direction", DIRECTION_OPTIONS, index=0, horizontal=False)
target_label = st.sidebar.selectbox("Forecast target", list(TARGET_OPTIONS.keys()), index=0)
target_col = TARGET_OPTIONS[target_label]
horizon = st.sidebar.slider("Forecast horizon (hours)", 1, 24, 6)

snapshot_time = pd.Timestamp(f"{selected_date} {selected_hour}")
research_snapshot = build_city_snapshot(traffic, snapshot_time, direction_mode=overview_direction)
current_snapshot = live_snapshot if use_live_snapshot else research_snapshot
current_snapshot_time = live_snapshot_time if use_live_snapshot and live_snapshot_time is not None and not pd.isna(live_snapshot_time) else snapshot_time
has_live_snapshot_fallback = use_live_snapshot and not live_snapshot.empty and live_snapshot_time is not None and not pd.isna(live_snapshot_time)

selected_series = prepare_selected_series_for_eda(traffic, selected_road, direction_mode=detail_direction)
order_search_mode = st.sidebar.radio("ARIMA order search", ["Automatic", "Manual"], index=0, horizontal=False)
default_search_bounds = {
    "pmax": 2,
    "dmax": 1,
    "qmax": 2,
    "rationale": "Seri waktu belum cukup untuk inferensi batas pencarian otomatis, sehingga default konservatif dipakai.",
}
auto_search_bounds = default_search_bounds
if not selected_series.empty and target_col in selected_series.columns:
    auto_search_bounds = suggest_arima_search_bounds(selected_series[target_col])

if order_search_mode == "Automatic":
    pmax = int(auto_search_bounds["pmax"])
    dmax = int(auto_search_bounds["dmax"])
    qmax = int(auto_search_bounds["qmax"])
    st.sidebar.caption(
        f"Pencarian orde otomatis: p=0..{pmax}, d=0..{dmax}, q=0..{qmax}."
    )
    st.sidebar.caption(str(auto_search_bounds.get("rationale") or ""))
else:
    pmax = st.sidebar.slider("Max p and q", 1, 4, 2)
    dmax = st.sidebar.slider("Max d", 0, 2, 1)
    qmax = pmax
    st.sidebar.caption(
        f"Pencarian orde manual: p=0..{pmax}, d=0..{dmax}, q=0..{qmax}."
    )

eda_payload_source = f"API endpoint ({API_BASE_URL_DEFAULT}/v1/eda/compact)"
eda_payload_warning = ""
try:
    eda_payload = get_eda_compact_api_cached(
        API_BASE_URL_DEFAULT,
        selected_road,
        detail_direction,
        target_col,
        EDA_CITY_LIMIT,
    )
except (HTTPError, URLError, TimeoutError, ValueError, OSError) as exc:
    eda_payload = build_local_eda_payload(traffic, selected_road, detail_direction, target_col, EDA_CITY_LIMIT)
    eda_payload_source = "Local fallback (API tidak aktif atau gagal diakses)"
    eda_payload_warning = str(exc)

eda_dataset = eda_payload.get("dataset", {})
eda_quality_df = records_to_frame(eda_payload.get("quality_metrics", []))
eda_citywide_trend_df = records_to_frame(eda_payload.get("citywide_trend", []), datetime_cols=("datetime",))
eda_correlation_df = records_to_frame(eda_payload.get("correlation", []))
eda_weekday_hour_df = records_to_frame(eda_payload.get("weekday_hour", []))
eda_hourly_distribution_df = records_to_frame(eda_payload.get("hourly_distribution", []))
eda_descriptive_df = records_to_frame(eda_payload.get("descriptive_stats", []))
eda_selected_meta = eda_payload.get("selected_series", {})
eda_notes = eda_payload.get("notes", [])

live_overlay = None
if live_provider != "OFF":
    if live_force_refresh:
        live_overlay = fetch_live_overlay(traffic, provider=live_provider, include_incidents=live_include_incidents, force_refresh=True)
    else:
        live_overlay = get_live_overlay_cached(
            live_provider,
            live_include_incidents,
            summary["rows"],
            summary["roads"],
            str(summary["date_end"]),
        )

selected_live_history = get_live_road_history_cached(selected_road, history_provider, live_history_hours)

study = None
if not selected_series.empty:
    study = run_arima_study(
        tuple(selected_series["datetime"].dt.strftime("%Y-%m-%d %H:%M:%S")),
        tuple(selected_series[target_col].astype(float).tolist()),
        horizon,
        pmax,
        dmax,
        qmax,
    )

st.title("Real-Time Traffic Congestion Web Mapping Using Statistical Time-Series Regression Model")
st.caption("Interactive Jakarta traffic web mapping with periodic live updates and ARIMA-based statistical time-series prediction.")
st.info(
    "Implementasi ini mengikuti tujuan penelitian: menyajikan pemetaan kemacetan kota secara real-time berbasis update periodik, "
    "serta prediksi statistik deret waktu ARIMA untuk analisis per ruas dan evaluasi 80:20."
)
snapshot_source_caption = "Latest collected live snapshot" if use_live_snapshot else f"Research dataset snapshot ({overview_direction})"
if use_live_snapshot and live_snapshot_provider != "-":
    snapshot_source_caption += f" | Provider: {live_snapshot_provider}"
st.caption(f"City snapshot aktif: {snapshot_source_caption}")

kpi_left, kpi_mid, kpi_right, kpi_last = st.columns(4)
kpi_left.metric("Roads in dataset", summary["roads"])
kpi_mid.metric("Rows", f"{summary['rows']:,}")
kpi_right.metric("Directions", summary["directions"])
kpi_last.metric("Snapshot", current_snapshot_time.strftime("%d %b %Y %H:%M") if not pd.isna(current_snapshot_time) else "-")

overview_tab, detail_tab, eda_tab, validation_tab, export_tab, methodology_tab = st.tabs(
    ["Real-Time City Mapping", "Road Detail", "EDA", "Validation", "Research Exports", "Methodology"]
)

with overview_tab:
    if current_snapshot.empty:
        if use_live_snapshot:
            st.warning("Belum ada latest collected live snapshot yang bisa ditampilkan.")
        else:
            st.warning("Tidak ada data pada snapshot yang dipilih.")
    else:
        top_road = current_snapshot.iloc[0]
        overview_a, overview_b, overview_c, overview_d = st.columns(4)
        if use_live_snapshot:
            overview_a.metric("Mapped live roads", int(current_snapshot["latitude"].notna().sum()))
            overview_b.metric("Live road matches", int(len(current_snapshot)))
            overview_c.metric("Mean live speed", f"{current_snapshot['avg_speed'].mean():.1f} km/h")
            overview_d.metric("Top live congestion", f"{top_road.road_name} ({top_road.congestion_score:.1f})")
            st.caption("Default city dashboard sekarang memakai latest collected live snapshot. Grafik historis dan ARIMA tetap memakai dataset penelitian.")
        else:
            overview_a.metric("Mapped roads", int(current_snapshot["latitude"].notna().sum()))
            overview_b.metric("Total vehicles", f"{current_snapshot['vehicle_total'].sum():,.0f}")
            overview_c.metric("Mean speed", f"{current_snapshot['avg_speed'].mean():.1f} km/h")
            overview_d.metric("Top congestion", f"{top_road.road_name} ({top_road.congestion_score:.1f})")

        if live_provider != "OFF":
            st.subheader("External live overlay")
            if not live_overlay:
                st.info("Live overlay belum dimuat.")
            elif not live_overlay.get("available"):
                live_error = live_overlay.get("error") or "Live overlay tidak tersedia."
                if has_live_snapshot_fallback:
                    st.info(
                        f"Permintaan live baru ke {live_provider} belum berhasil. "
                        f"Dashboard tetap memakai latest successful live snapshot "
                        f"{current_snapshot_time:%Y-%m-%d %H:%M} ({live_snapshot_provider}). "
                        f"Detail terakhir dari provider: {live_error}"
                    )
                else:
                    st.warning(live_error)
            else:
                live_meta = live_overlay.get("meta", {})
                live_a, live_b, live_c, live_d = st.columns(4)
                live_a.metric("Provider", live_overlay.get("provider", "-"))
                live_b.metric("Live flow items", int(live_meta.get("flow_count", len(live_overlay.get("flow_items", [])))))
                live_c.metric("Live incidents", int(live_meta.get("incident_count", len(live_overlay.get("incident_items", [])))))
                live_d.metric("Fetched at", live_overlay.get("fetched_at") or "-")
                if live_overlay.get("warnings"):
                    warning_rows = live_overlay["warnings"]
                    if len(warning_rows) == 1:
                        st.info(str(warning_rows[0]))
                    else:
                        st.info(f"{len(warning_rows)} warning live overlay. Contoh: {warning_rows[0]}")

        st.subheader("Collected live history")
        if live_collection_summary["total_snapshots"] == 0:
            st.info(
                "Histori live belum terkumpul. Gunakan tombol `Store live snapshot now` "
                "atau jalankan scheduler koleksi otomatis."
            )
        else:
            hist_a, hist_b, hist_c, hist_d = st.columns(4)
            hist_a.metric("Snapshots stored", int(live_collection_summary["total_snapshots"]))
            hist_b.metric(
                f"Last {live_collection_summary['window_hours']}h",
                int(live_collection_summary["snapshots_last_window"]),
            )
            hist_c.metric("Latest collected", live_collection_summary.get("latest_fetched_at") or "-")
            hist_d.metric("Road matches", int(live_collection_summary["latest_road_match_count"]))
            if live_collection_summary.get("latest_error"):
                if has_live_snapshot_fallback:
                    st.info(
                        f"Koleksi live terbaru gagal, tetapi snapshot aktif tetap memakai hasil sukses terakhir "
                        f"{current_snapshot_time:%Y-%m-%d %H:%M} ({live_snapshot_provider}). "
                        f"Error collector terakhir: {live_collection_summary['latest_error']}"
                    )
                else:
                    st.warning(f"Snapshot terakhir error: {live_collection_summary['latest_error']}")
            if not latest_collected_live.empty:
                st.dataframe(
                    latest_collected_live.head(20),
                    use_container_width=True,
                    hide_index=True,
                )

        st.subheader("Live scheduler monitor")
        scheduler_task = live_scheduler_monitor.get("task", {})
        sched_a, sched_b, sched_c, sched_d = st.columns(4)
        sched_a.metric("Task state", scheduler_task.get("state") or ("Missing" if not scheduler_task.get("exists") else "-"))
        sched_b.metric("Next run", scheduler_task.get("next_run_time") or "-")
        sched_c.metric("Last run", scheduler_task.get("last_run_time") or "-")
        sched_d.metric("Last result", scheduler_task.get("last_task_result") if scheduler_task.get("last_task_result") is not None else "-")
        if scheduler_task.get("error"):
            st.warning(f"Scheduler monitor error: {scheduler_task['error']}")
        elif not scheduler_task.get("exists"):
            st.info("Scheduled task koleksi live belum terdaftar. Gunakan scripts/register_live_snapshot_task.ps1 atau setup_live_snapshot_automation.ps1.")
        else:
            st.caption(
                f"Task `{scheduler_task.get('task_name')}` state `{scheduler_task.get('state')}` "
                f"dengan interval `{scheduler_task.get('repetition_interval') or '-'}`."
            )

        recent_monitor_rows = pd.DataFrame(live_scheduler_monitor.get("recent_snapshots", []))
        monitor_left, monitor_right = st.columns(2)
        with monitor_left:
            if recent_monitor_rows.empty:
                st.info("Belum ada snapshot recent untuk panel monitor.")
            else:
                st.dataframe(recent_monitor_rows.head(6), use_container_width=True, hide_index=True)
        with monitor_right:
            log_tail = live_scheduler_monitor.get("log_tail", [])
            if log_tail:
                st.code("\n".join(str(line) for line in log_tail), language="text")
            else:
                st.info(f"Log scheduler belum tersedia di {live_scheduler_monitor.get('log_path')}.")

        map_col, status_col = st.columns([2, 1])
        with map_col:
            st.subheader("Interactive congestion map")
            map_view_mode = st.radio(
                "Map view",
                ["Focused selected road area", "Citywide overview"],
                horizontal=True,
                key="city_map_view_mode",
            )
            map_overlay = live_overlay if use_live_snapshot else None
            focus_map = map_view_mode == "Focused selected road area"
            city_map = build_city_map(
                current_snapshot,
                live_overlay=map_overlay,
                focus_road=selected_road if focus_map else None,
            )
            if focus_map:
                st.caption(
                    "Peta difokuskan ke ruas yang dipilih. Koridor hijau, oranye, dan merah mengikuti centerline/polyline "
                    "ruas yang tersimpan pada cache geometry lokal agar bentuk jalan tetap terbaca."
                )
            elif use_live_snapshot and map_overlay and map_overlay.get("available"):
                st.caption("Mode live citywide menampilkan koridor semua ruas dari centerline/polyline cache sesuai status snapshot aktif.")
            html(city_map._repr_html_(), height=560)
        with status_col:
            st.subheader("Status distribution")
            st.plotly_chart(make_status_bar(current_snapshot), use_container_width=True)
            snapshot_table_cols = (
                ["road_name", "status", "congestion_score", "avg_speed", "free_flow_speed", "provider_name"]
                if use_live_snapshot
                else ["road_name", "status", "congestion_score", "vehicle_total", "vol_smp", "avg_speed"]
            )
            st.dataframe(
                current_snapshot[[col for col in snapshot_table_cols if col in current_snapshot.columns]].head(10),
                use_container_width=True,
                hide_index=True,
            )

        if live_overlay and live_overlay.get("available") and live_overlay.get("road_matches"):
            st.subheader("Live provider matches to research roads")
            live_match_df = pd.DataFrame(live_overlay["road_matches"])
            shown_cols = [col for col in ["matched_road_name", "provider", "provider_name", "live_speed", "free_flow_speed", "live_score", "live_status"] if col in live_match_df.columns]
            st.dataframe(live_match_df[shown_cols].head(20), use_container_width=True, hide_index=True)

        st.download_button(
            "Download current snapshot CSV",
            current_snapshot.to_csv(index=False).encode("utf-8"),
            file_name=(
                f"live_snapshot_{current_snapshot_time:%Y%m%d_%H%M}_{history_provider.lower()}.csv"
                if use_live_snapshot and not pd.isna(current_snapshot_time)
                else f"snapshot_{snapshot_time:%Y%m%d_%H%M}_{overview_direction.lower()}.csv"
            ),
            mime="text/csv",
        )
        if summary["coord_missing"]:
            st.caption("Road tanpa koordinat dan belum tampil di peta: " + ", ".join(summary["coord_missing"]))

with detail_tab:
    if selected_series.empty:
        st.warning("Ruas yang dipilih tidak memiliki data untuk arah tersebut.")
    else:
        latest_row = selected_series.iloc[-1]
        current_snapshot_row = current_snapshot[current_snapshot["road_name"] == selected_road].head(1)
        current_status = current_snapshot_row["status"].iloc[0] if not current_snapshot_row.empty else "-"
        current_score = current_snapshot_row["congestion_score"].iloc[0] if not current_snapshot_row.empty else math.nan
        live_match = None
        if use_live_snapshot and not current_snapshot_row.empty:
            live_match = current_snapshot_row.iloc[0].to_dict()
        elif live_overlay and live_overlay.get("road_matches"):
            for item in live_overlay["road_matches"]:
                if item.get("matched_road_name") == selected_road:
                    live_match = item
                    break

        detail_a, detail_b, detail_c, detail_d = st.columns(4)
        detail_a.metric("Current status", current_status)
        detail_b.metric("Congestion score", format_number(current_score))
        detail_c.metric(target_label, format_number(latest_row[target_col]))
        detail_speed = latest_row["avg_speed"]
        if use_live_snapshot and not current_snapshot_row.empty and not pd.isna(current_snapshot_row["avg_speed"].iloc[0]):
            detail_speed = current_snapshot_row["avg_speed"].iloc[0]
        detail_d.metric("Avg speed", f"{detail_speed:.1f} km/h")
        if use_live_snapshot:
            st.caption("Current status di atas memakai latest collected live snapshot. Profil historis, validasi, dan forecast tetap memakai dataset penelitian.")

        if use_live_snapshot or live_provider != "OFF":
            live_left, live_mid, live_right = st.columns(3)
            live_provider_value = live_match.get("provider") if live_match else (live_snapshot_provider if use_live_snapshot else live_provider)
            live_status_value = live_match.get("live_status", live_match.get("status")) if live_match else "-"
            live_speed_value = None
            if live_match:
                live_speed_value = live_match.get("live_speed", live_match.get("avg_speed"))
            live_left.metric("Live provider", live_provider_value)
            live_mid.metric("Live status", live_status_value)
            live_right.metric(
                "Live speed",
                f"{format_number(live_speed_value, 1)} km/h" if live_speed_value is not None else "-",
            )
            if live_overlay and not live_overlay.get("available"):
                st.warning(live_overlay.get("error") or "Live overlay tidak tersedia.")
            elif live_match:
                st.caption(
                    f"Overlay live {live_provider_value} terpasang pada ruas ini "
                    f"dengan skor {format_number(live_match.get('live_score', live_match.get('congestion_score')), 1)} dan free-flow "
                    f"{format_number(live_match.get('free_flow_speed'), 1)} km/h."
                )
            else:
                st.caption("Belum ada kecocokan live overlay yang meyakinkan untuk ruas ini.")

        st.subheader(f"Collected live history: {selected_road}")
        if selected_live_history.empty:
            st.info(
                "Belum ada histori live untuk ruas ini. Simpan snapshot manual atau aktifkan scheduler koleksi."
            )
        else:
            latest_live_history_row = selected_live_history.sort_values("fetched_at").iloc[-1]
            hist_left, hist_mid, hist_right = st.columns(3)
            hist_left.metric("Latest live status", latest_live_history_row.get("live_status") or "-")
            hist_mid.metric(
                "Latest live speed",
                f"{format_number(latest_live_history_row.get('live_speed'), 1)} km/h"
                if latest_live_history_row.get("live_speed") is not None
                else "-",
            )
            hist_right.metric("Collected points", int(len(selected_live_history)))
            st.plotly_chart(
                make_live_history_chart(selected_live_history, selected_road),
                use_container_width=True,
            )

        st.subheader(f"Historical profile: {selected_road} ({detail_direction})")
        st.plotly_chart(make_history_chart(selected_series, target_col, target_label), use_container_width=True)

        left, right = st.columns(2)
        with left:
            st.subheader("Hourly pattern")
            st.plotly_chart(make_profile_chart(selected_series, target_col), use_container_width=True)
        with right:
            st.subheader("Forecast horizon")
            if study and "error" not in study:
                st.plotly_chart(make_forecast_chart(study, target_label), use_container_width=True)
                st.dataframe(study["forecast"], use_container_width=True, hide_index=True)
                st.download_button(
                    "Download road forecast CSV",
                    study["forecast"].to_csv(index=False).encode("utf-8"),
                    file_name=f"forecast_{selected_road.replace(' ', '_').replace('|', '_')}_{detail_direction.lower()}.csv",
                    mime="text/csv",
                )
            elif study:
                st.warning(study["error"])

with eda_tab:
    st.subheader("Exploratory Data Analysis")
    st.caption(
        "EDA ditampilkan eksplisit untuk mendukung metodologi paper: memeriksa kualitas data, pola temporal, "
        "dan hubungan antar-variabel sebelum pemodelan ARIMA."
    )
    st.caption(f"Sumber data EDA aktif: {eda_payload_source}")
    if eda_payload_warning:
        st.info(f"Fallback ke komputasi lokal karena endpoint EDA tidak tersedia: {eda_payload_warning}")
    if eda_notes:
        st.info(" ".join(str(note) for note in eda_notes))

    dataset_rows = int(eda_dataset.get("rows", summary["rows"]))
    dataset_roads = int(eda_dataset.get("roads", summary["roads"]))
    date_start = pd.to_datetime(eda_dataset.get("date_start"), errors="coerce")
    date_end = pd.to_datetime(eda_dataset.get("date_end"), errors="coerce")
    eda_a, eda_b, eda_c, eda_d = st.columns(4)
    eda_a.metric("Rows", f"{dataset_rows:,}")
    eda_b.metric("Roads", dataset_roads)
    eda_c.metric(
        "Datetime span",
        f"{date_start:%Y-%m-%d} to {date_end:%Y-%m-%d}" if not pd.isna(date_start) and not pd.isna(date_end) else "-",
    )
    eda_d.metric("Selected series points", int(eda_selected_meta.get("points", 0)))

    st.dataframe(eda_quality_df, use_container_width=True, hide_index=True)

    eda_top_left, eda_top_right = st.columns(2)
    with eda_top_left:
        st.plotly_chart(make_citywide_trend_chart(eda_citywide_trend_df), use_container_width=True)
    with eda_top_right:
        st.plotly_chart(
            make_correlation_heatmap_from_cells(
                eda_correlation_df,
                "Correlation between core traffic variables",
            ),
            use_container_width=True,
        )

    if eda_weekday_hour_df.empty:
        st.info("Ruas terpilih belum memiliki seri waktu yang cukup untuk visualisasi pola EDA per ruas.")
    else:
        eda_bottom_left, eda_bottom_right = st.columns(2)
        with eda_bottom_left:
            st.plotly_chart(
                make_weekday_hour_heatmap_from_cells(
                    eda_weekday_hour_df,
                    f"Weekday-hour heatmap: {eda_selected_meta.get('road_name', selected_road)} ({eda_selected_meta.get('target', target_col)})",
                    str(eda_selected_meta.get("target", target_col)),
                ),
                use_container_width=True,
            )
        with eda_bottom_right:
            st.plotly_chart(
                make_hourly_distribution_summary_chart(
                    eda_hourly_distribution_df,
                    f"Hourly distribution summary: {eda_selected_meta.get('road_name', selected_road)} ({eda_selected_meta.get('target', target_col)})",
                    str(eda_selected_meta.get("target", target_col)),
                ),
                use_container_width=True,
            )

        st.subheader("Selected road descriptive statistics")
        st.dataframe(
            eda_descriptive_df,
            use_container_width=True,
            hide_index=True,
        )

with validation_tab:
    st.subheader("ARIMA validation aligned to the paper")
    st.caption("Split data 80:20, pilih orde ARIMA pada data train, evaluasi pada data test, lalu fit ulang untuk forecast horizon.")
    st.caption(
        f"Mode pencarian orde saat ini: {order_search_mode}. "
        f"Ruang kandidat yang diuji: p=0..{pmax}, d=0..{dmax}, q=0..{qmax}."
    )
    if order_search_mode == "Automatic":
        st.caption(str(auto_search_bounds.get("rationale") or ""))

    if not study:
        st.warning("Data ruas tidak tersedia untuk validasi.")
    elif "error" in study:
        st.warning(study["error"])
    else:
        metrics = study["metrics"]
        order_text = f"ARIMA{study['order']}"
        search_bounds = study.get("search_bounds", {"pmax": pmax, "dmax": dmax, "qmax": qmax})
        val_a, val_b, val_c, val_d, val_e, val_f = st.columns(6)
        val_a.metric("Model", order_text)
        val_b.metric("Train", study["train_size"])
        val_c.metric("Test", study["test_size"])
        val_d.metric("RMSE", format_number(metrics["rmse"], 2))
        val_e.metric("MAE", format_number(metrics["mae"], 2))
        val_f.metric("MAPE", f"{metrics['mape']:.2f}%")
        st.caption(
            f"Model terbaik dipilih otomatis dari kandidat p=0..{search_bounds['pmax']}, "
            f"d=0..{search_bounds['dmax']}, q=0..{search_bounds['qmax']}."
        )

        diag_a, diag_b = st.columns(2)
        diag_a.metric("ADF p-value", format_number(study["adf_pvalue"], 4))
        diag_b.metric("Ljung-Box p-value", format_number(study["ljungbox_pvalue"], 4))

        interpretation = []
        if not pd.isna(study["adf_pvalue"]):
            if study["adf_pvalue"] <= 0.05:
                interpretation.append("ADF menunjukkan deret cukup stasioner atau tidak jauh dari stasioner.")
            else:
                interpretation.append("ADF menunjukkan deret belum stasioner penuh; diferensiasi dalam ARIMA menjadi penting.")
        if not pd.isna(study["ljungbox_pvalue"]):
            if study["ljungbox_pvalue"] > 0.05:
                interpretation.append("Residual train tidak menunjukkan autokorelasi kuat pada uji Ljung-Box.")
            else:
                interpretation.append("Residual train masih menyisakan autokorelasi; ruang perbaikan model masih ada.")
        if interpretation:
            st.info(" ".join(interpretation))

        top_left, top_right = st.columns(2)
        with top_left:
            st.plotly_chart(make_holdout_chart(study, target_label), use_container_width=True)
        with top_right:
            st.plotly_chart(make_residual_chart(study["residuals"]), use_container_width=True)

        bottom_left, bottom_right = st.columns(2)
        with bottom_left:
            st.plotly_chart(make_lag_chart(study["acf"], "ACF"), use_container_width=True)
        with bottom_right:
            st.plotly_chart(make_lag_chart(study["pacf"], "PACF"), use_container_width=True)

        st.dataframe(study["test_predictions"], use_container_width=True, hide_index=True)

with export_tab:
    st.subheader("Bab 4 exports")
    st.caption("Gunakan exporter batch untuk menghasilkan ranking performa model seluruh ruas, lalu tampilkan hasilnya di sini.")
    generate_export_now = st.button("Generate latest ranking export", key=f"generate-export-{overview_direction}-{target_col}")
    if generate_export_now:
        result = export_bab4_tables(
            data_dir="data",
            output_dir=EXPORT_DIR,
            direction_mode=overview_direction,
            target_col=target_col,
        )
        st.success(
            f"Export terbaru selesai: {result['rows']} ruas, {result['valid_models']} model valid, {result['error_count']} error."
        )

    export_df = load_export_ranking(overview_direction, target_col)
    if export_df.empty:
        st.warning("File export belum tersedia untuk kombinasi arah dan target ini.")
        st.code(
            f"python -m utils.research_exports --direction {overview_direction} --target {target_col}",
            language="powershell",
        )
    else:
        valid_export = export_df[export_df["error_message"].isna()].copy() if "error_message" in export_df.columns else export_df.copy()
        export_a, export_b, export_c = st.columns(3)
        export_a.metric("Rows exported", len(export_df))
        export_b.metric("Valid models", int(valid_export.shape[0]))
        export_c.metric("Best composite rank", valid_export["road_name"].iloc[0] if not valid_export.empty else "-")

        display_cols = [
            "composite_rank",
            "road_name",
            "order_text",
            "rmse",
            "mae",
            "mape",
            "forecast_quality",
            "adf_pvalue",
            "ljungbox_pvalue",
        ]
        shown_cols = [col for col in display_cols if col in export_df.columns]
        st.dataframe(export_df[shown_cols].head(20), use_container_width=True, hide_index=True)

        export_path = EXPORT_DIR / f"road_metrics_{overview_direction.lower()}_{target_col}.csv"
        summary_path = EXPORT_DIR / f"road_metrics_{overview_direction.lower()}_{target_col}_summary.md"
        st.download_button(
            "Download ranking CSV",
            export_path.read_bytes(),
            file_name=export_path.name,
            mime="text/csv",
        )
        if summary_path.exists():
            st.download_button(
                "Download summary markdown",
                summary_path.read_text(encoding="utf-8"),
                file_name=summary_path.name,
                mime="text/markdown",
            )

with methodology_tab:
    st.subheader("Research alignment")
    st.markdown(
        """
1. Tujuan sistem: membangun web mapping kemacetan Jakarta secara real-time dengan model statistik deret waktu ARIMA untuk prediksi lalu lintas.
2. Data utama: dataset lalu lintas per jam tahun 2025 dengan variabel `datetime`, `road_name`, `direction`, `vehicle_total`, `VOL_SMP`, dan `AVG_SPD`.
3. Preprocessing: data dibersihkan, dinormalisasi per ruas, dipetakan ke koordinat, lalu dibentuk menjadi deret waktu untuk analisis dan visualisasi.
4. Exploratory Data Analysis: tab EDA menampilkan tren kota, korelasi variabel, pola weekday-hour, distribusi per jam, dan statistik deskriptif untuk ruas terpilih.
5. Real-time web mapping: dashboard kota dapat memakai latest collected live snapshot dari provider dan refresh periodik setiap 5, 15, atau 60 menit.
6. Congestion scoring: status `Lancar`, `Padat`, `Macet` dihitung dari kombinasi `VOL_SMP` historis dan penurunan `AVG_SPD`, sedangkan live snapshot memakai `live_score` provider.
7. Modeling: detail ruas memakai ARIMA dengan split validasi 80:20, pemilihan orde `(p,d,q)`, dan forecast horizon untuk prediksi jangka pendek.
8. Diagnostics: aplikasi menampilkan ADF, Ljung-Box, ACF, PACF, residual, holdout prediction, RMSE, MAE, dan MAPE.
9. Posisi metodologis: forecasting tetap berbasis dataset penelitian yang terkontrol, sedangkan peta kota menonjolkan kondisi live terkini untuk memenuhi tujuan real-time web mapping.
        """
    )

    dataset_left, dataset_right = st.columns([1, 1])
    with dataset_left:
        st.subheader("Dataset summary")
        st.write(f"Tanggal awal: **{summary['date_start']:%Y-%m-%d %H:%M}**")
        st.write(f"Tanggal akhir: **{summary['date_end']:%Y-%m-%d %H:%M}**")
        st.write(f"Jumlah ruas: **{summary['roads']}**")
        st.write(f"Jumlah baris: **{summary['rows']:,}**")
        st.write(f"Arah lalu lintas: **{summary['directions']}**")
        if summary["coord_missing"]:
            st.write("Koordinat belum tersedia untuk ruas berikut:")
            st.write(", ".join(summary["coord_missing"]))
    with dataset_right:
        st.subheader("Data preview")
        preview_cols = [
            "datetime",
            "road_name",
            "direction",
            "vehicle_total",
            "vol_smp",
            "avg_speed",
            "latitude",
            "longitude",
        ]
        st.dataframe(traffic[preview_cols].head(20), use_container_width=True, hide_index=True)

    st.subheader("Operational commands")
    st.code(
        "python -m utils.workbook_importer --source \"C:\\path\\to\\traffic_counting.xlsx\" --data-dir data",
        language="powershell",
    )
    st.code(
        "Copy-Item .env.example .env\nnotepad .env",
        language="powershell",
    )
    st.code(
        "powershell -ExecutionPolicy Bypass -File .\\scripts\\start_api.ps1",
        language="powershell",
    )
    st.code(
        "powershell -ExecutionPolicy Bypass -File .\\scripts\\start_dashboard.ps1",
        language="powershell",
    )
    st.code(
        "powershell -ExecutionPolicy Bypass -File .\\scripts\\start_hybrid_stack.ps1",
        language="powershell",
    )
    st.code(
        "powershell -ExecutionPolicy Bypass -File .\\scripts\\register_live_snapshot_task.ps1 -Provider TOMTOM -IntervalMinutes 5 -ForceRefresh",
        language="powershell",
    )
    st.code(
        "python -m utils.research_exports --direction BOTH --target vol_smp",
        language="powershell",
    )
    st.code(
        "GET /snapshot?source=AUTO\nGET /snapshot/compact?source=LIVE&provider=TOMTOM\nGET /road/Antasari/study/compact?direction=BOTH&target=vol_smp&horizon=6&history_limit=12",
        language="text",
    )
    st.code(
        "GET /v1/snapshot/compact?source=AUTO\nGET /v1/eda/compact?road_name=Antasari&target=vol_smp\nGET /v1/road/Antasari/study/compact\nGET /v1/exports/ranking/latest?direction=BOTH&target=vol_smp",
        language="text",
    )
    st.code(
        "GET /v1/live/providers\nGET /v1/live/overlay?provider=TOMTOM",
        language="text",
    )
    st.code(
        "powershell -ExecutionPolicy Bypass -File .\\scripts\\register_hourly_import_task.ps1 "
        "-WorkbookPath \"C:\\path\\to\\traffic_counting.xlsx\"",
        language="powershell",
    )
    st.code(
        "http://127.0.0.1:8000/client/compact",
        language="text",
    )
    st.code(
        "http://127.0.0.1:8000/client/mobile",
        language="text",
    )

    st.subheader("Documentation")
    st.markdown(
        """
`docs/api_mobile.md` menjelaskan endpoint ringkas untuk frontend/mobile.  
`docs/windows_scheduler.md` menjelaskan otomasi impor workbook per jam di Windows.  
`docs/skripsi_metodologi_hasil.md` berisi template metodologi dan hasil skripsi yang konsisten dengan aplikasi.
`docs/json_contract_v1.md` menjelaskan kontrak JSON stabil untuk klien produksi.
`docs/live_hybrid_setup.md` menjelaskan setup HERE/TomTom untuk overlay live mode hybrid.
        """
    )

    st.download_button(
        "Download master dataset CSV",
        traffic.to_csv(index=False).encode("utf-8"),
        file_name="jakarta_traffic_master_dataset.csv",
        mime="text/csv",
    )
