from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import pandas as pd

try:
    from fastapi import FastAPI, HTTPException, Query
    from fastapi.responses import FileResponse, HTMLResponse
    from fastapi.staticfiles import StaticFiles
except ImportError as exc:  # pragma: no cover
    raise RuntimeError(
        "FastAPI belum terpasang. Install dependensi di requirements.txt sebelum menjalankan api.py."
    ) from exc

from utils.city_map import build_city_map_html
from utils.env_loader import load_local_env
from utils.api_contracts import (
    EDACompactResponse,
    HealthResponse,
    LiveHistoryMonitorResponse,
    LiveHistoryLatestResponse,
    LiveHistorySummaryResponse,
    LiveRoadHistoryResponse,
    LiveOverlayResponse,
    LiveProviderStatusResponse,
    RoadListResponse,
    RoadMetricExportGenerationResponse,
    RoadMetricExportResponse,
    RoadSeriesResponse,
    RoadStudyCompactResponse,
    SnapshotCompactResponse,
    SummaryResponse,
)
from utils.eda_data import (
    build_citywide_trend_frame,
    build_correlation_cells,
    build_descriptive_stats_frame,
    build_eda_quality_metrics,
    build_hourly_distribution_frame,
    build_weekday_hour_frame,
)
from utils.live_history import (
    default_live_history_db,
    load_latest_live_snapshot_rows,
    load_live_history_summary,
    load_live_road_history,
)
from utils.live_monitor import build_live_scheduler_monitor
from utils.road_geometry import load_road_centerlines
from utils.live_snapshot import build_live_snapshot_frame
from utils.research_data import (
    build_city_snapshot,
    load_master_traffic,
    prepare_hourly_series,
    summarize_dataset,
)
from utils.live_traffic import fetch_live_overlay, provider_status
from utils.research_exports import export_bab4_tables, prepare_model_series
from utils.research_models import run_arima_study


load_local_env()


TARGET_OPTIONS = {"vol_smp", "vehicle_total"}
DIRECTION_OPTIONS = {"BOTH", "INBOUND", "OUTBOUND"}
SNAPSHOT_SOURCE_OPTIONS = {"AUTO", "LIVE", "RESEARCH"}
MAP_VIEW_OPTIONS = {"FOCUS", "CITY"}
FRONTEND_DIR = Path(__file__).resolve().parent / "frontend"
EXPORT_DIR = Path(__file__).resolve().parent / "exports" / "latest"
LIVE_HISTORY_DB = default_live_history_db(Path(__file__).resolve().parent / "data")
LIVE_HISTORY_LOG = Path(__file__).resolve().parent / "logs" / "live_snapshot_collection.log"
LIVE_TASK_NAME_DEFAULT = "JakartaTrafficLiveSnapshotCollection"

app = FastAPI(
    title="Jakarta Traffic Research API",
    description="Snapshot kemacetan kota, seri waktu per ruas, dan studi ARIMA untuk dashboard penelitian.",
    version="1.0.0",
)

STATIC_DIR = Path(__file__).resolve().parent / "frontend" / "static"
if STATIC_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@lru_cache(maxsize=1)
def get_traffic() -> pd.DataFrame:
    return load_master_traffic("data")


def _parse_direction(direction: str) -> str:
    normalized = direction.upper()
    if normalized not in DIRECTION_OPTIONS:
        raise HTTPException(status_code=400, detail="direction harus salah satu dari BOTH, INBOUND, OUTBOUND")
    return normalized


def _parse_target(target: str) -> str:
    normalized = target.lower()
    if normalized not in TARGET_OPTIONS:
        raise HTTPException(status_code=400, detail="target harus vol_smp atau vehicle_total")
    return normalized


def _parse_snapshot_source(source: str | None) -> str:
    normalized = str(source or "AUTO").upper()
    if normalized not in SNAPSHOT_SOURCE_OPTIONS:
        raise HTTPException(status_code=400, detail="source harus AUTO, LIVE, atau RESEARCH")
    return normalized


def _parse_map_view(view: str | None) -> str:
    normalized = str(view or "FOCUS").upper()
    if normalized not in MAP_VIEW_OPTIONS:
        raise HTTPException(status_code=400, detail="view harus FOCUS atau CITY")
    return normalized


def _resolve_snapshot_time(at: str | None) -> pd.Timestamp:
    traffic = get_traffic()
    if at is None:
        return traffic["datetime"].max()
    resolved = pd.to_datetime(at, errors="coerce")
    if pd.isna(resolved):
        raise HTTPException(status_code=400, detail="Format datetime snapshot tidak valid.")
    return resolved


def _serialize_datetime(value: object) -> str | None:
    timestamp = pd.to_datetime(value, errors="coerce")
    if pd.isna(timestamp):
        return None
    return timestamp.strftime("%Y-%m-%d %H:%M:%S")


def _records(frame: pd.DataFrame, limit: int | None = None) -> list[dict[str, object]]:
    work = frame.copy()
    if limit is not None:
        work = work.tail(limit)
    if "datetime" in work.columns:
        work["datetime"] = work["datetime"].map(_serialize_datetime)
    return work.to_dict(orient="records")


def _json_ready_records(frame: pd.DataFrame, limit: int | None = None) -> list[dict[str, object]]:
    work = frame.copy()
    if limit is not None:
        work = work.tail(limit)
    for column in work.columns:
        if column in {"datetime", "fetched_at"} or pd.api.types.is_datetime64_any_dtype(work[column]):
            work[column] = work[column].map(_serialize_datetime)
    work = work.where(pd.notna(work), None)
    return work.to_dict(orient="records")


def _snapshot_summary(snapshot_df: pd.DataFrame) -> dict[str, object]:
    top_road = snapshot_df.sort_values("congestion_score", ascending=False).iloc[0]
    vehicle_series = (
        pd.to_numeric(snapshot_df["vehicle_total"], errors="coerce")
        if "vehicle_total" in snapshot_df.columns
        else pd.Series(dtype=float)
    )
    speed_series = (
        pd.to_numeric(snapshot_df["avg_speed"], errors="coerce")
        if "avg_speed" in snapshot_df.columns
        else pd.Series(dtype=float)
    )
    return {
        "total_roads": int(len(snapshot_df)),
        "mapped_roads": int(snapshot_df["latitude"].notna().sum()),
        "total_vehicle": float(vehicle_series.dropna().sum()) if not vehicle_series.dropna().empty else 0.0,
        "mean_speed": float(speed_series.dropna().mean()) if not speed_series.dropna().empty else 0.0,
        "status_counts": {str(key): int(value) for key, value in snapshot_df["status"].value_counts().to_dict().items()},
        "top_congestion": {
            "road_name": str(top_road["road_name"]),
            "congestion_score": float(top_road["congestion_score"]),
            "status": str(top_road["status"]),
        },
    }


def _compact_snapshot_rows(snapshot_df: pd.DataFrame) -> list[dict[str, object]]:
    cols = [
        "road_name",
        "vehicle_total",
        "vol_smp",
        "avg_speed",
        "congestion_score",
        "status",
        "latitude",
        "longitude",
        "provider",
        "provider_name",
        "free_flow_speed",
        "snapshot_provider",
        "snapshot_id",
        "fetched_at",
    ]
    compact = snapshot_df[[col for col in cols if col in snapshot_df.columns]].sort_values("congestion_score", ascending=False).copy()
    return _json_ready_records(compact)


def _compact_study_payload(
    road_name: str,
    direction_mode: str,
    target_col: str,
    series_df: pd.DataFrame,
    study: dict[str, object],
    history_limit: int,
) -> dict[str, object]:
    recent_actuals = series_df[["datetime", target_col]].rename(columns={target_col: "actual"})
    recent_actuals = recent_actuals.dropna()
    forecast_df = study["forecast"].copy()
    holdout_tail = study["test_predictions"].copy()
    latest_actual = recent_actuals.iloc[-1]

    return {
        "road_name": road_name,
        "direction": direction_mode,
        "target": target_col,
        "order": study["order"],
        "aic": study["aic"],
        "train_size": study["train_size"],
        "test_size": study["test_size"],
        "metrics": study["metrics"],
        "diagnostics": {
            "adf_pvalue": study["adf_pvalue"],
            "ljungbox_pvalue": study["ljungbox_pvalue"],
        },
        "latest_actual": {
            "datetime": _serialize_datetime(latest_actual["datetime"]),
            "actual": float(latest_actual["actual"]),
        },
        "recent_actuals": _records(recent_actuals, limit=history_limit),
        "holdout_tail": _records(holdout_tail, limit=history_limit),
        "forecast": _records(forecast_df),
        "forecast_summary": {
            "horizon": int(len(forecast_df)),
            "mean_forecast": float(forecast_df["forecast"].mean()),
            "peak_forecast": float(forecast_df["forecast"].max()),
        },
    }


def _load_latest_ranking_export(direction: str, target: str) -> dict[str, object]:
    path = _ranking_export_paths(direction, target)["json"]
    if not path.exists():
        raise HTTPException(
            status_code=404,
            detail=(
                "File export belum tersedia. Jalankan exporter terlebih dahulu, misalnya "
                "`python -m utils.research_exports --direction BOTH --target vol_smp`."
            ),
        )
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _generate_latest_ranking_export(direction: str, target: str, horizon: int, pmax: int, dmax: int) -> dict[str, object]:
    result = export_bab4_tables(
        data_dir=Path(__file__).resolve().parent / "data",
        output_dir=EXPORT_DIR,
        direction_mode=direction,
        target_col=target,
        horizon=horizon,
        pmax=pmax,
        dmax=dmax,
    )
    return {
        "generated_at": _serialize_datetime(pd.Timestamp.now()),
        "direction": direction,
        "target": target,
        **result,
    }


def _parse_live_provider(provider: str | None) -> str:
    normalized = str(provider or "OFF").upper()
    if normalized not in {"OFF", "HERE", "TOMTOM", "AUTO"}:
        raise HTTPException(status_code=400, detail="provider harus OFF, HERE, TOMTOM, atau AUTO")
    return normalized


def _parse_export_kind(kind: str | None) -> str:
    normalized = str(kind or "csv").lower()
    if normalized not in {"csv", "json", "top_csv", "summary_md"}:
        raise HTTPException(status_code=400, detail="kind harus csv, json, top_csv, atau summary_md")
    return normalized


def _parse_history_provider(provider: str | None) -> str | None:
    normalized = str(provider or "ALL").upper()
    if normalized in {"", "ALL", "AUTO"}:
        return None
    if normalized not in {"HERE", "TOMTOM"}:
        raise HTTPException(status_code=400, detail="provider histori harus HERE, TOMTOM, AUTO, atau ALL")
    return normalized


def _ranking_export_paths(direction: str, target: str) -> dict[str, Path]:
    stem = f"road_metrics_{direction.lower()}_{target}"
    return {
        "csv": EXPORT_DIR / f"{stem}.csv",
        "json": EXPORT_DIR / f"{stem}.json",
        "top_csv": EXPORT_DIR / f"{stem}_top5.csv",
        "summary_md": EXPORT_DIR / f"{stem}_summary.md",
    }


def _resolve_road_name(traffic: pd.DataFrame, road_name: str | None) -> str:
    road_names = sorted(traffic["road_name"].dropna().unique().tolist())
    if not road_names:
        raise HTTPException(status_code=404, detail="Dataset ruas kosong.")
    if road_name is None or road_name == "":
        return "Antasari" if "Antasari" in road_names else road_names[0]
    if road_name not in road_names:
        raise HTTPException(status_code=404, detail="Ruas tidak ditemukan.")
    return road_name


def _prepare_eda_series(traffic: pd.DataFrame, road_name: str, direction_mode: str) -> pd.DataFrame:
    series_df = prepare_hourly_series(traffic, road_name, direction_mode=direction_mode)
    if series_df.empty:
        return series_df
    series_df = series_df.set_index("datetime").asfreq("h")
    fill_cols = [col for col in ["vehicle_total", "vol_smp", "avg_speed"] if col in series_df.columns]
    if fill_cols:
        series_df[fill_cols] = series_df[fill_cols].interpolate(limit_direction="both")
    return series_df.reset_index()


def _summary_payload() -> dict[str, object]:
    traffic = get_traffic()
    info = summarize_dataset(traffic)
    return {
        "rows": info["rows"],
        "roads": info["roads"],
        "directions": info["directions"],
        "date_start": str(info["date_start"]),
        "date_end": str(info["date_end"]),
        "coord_missing": info["coord_missing"],
    }


def _build_research_snapshot_payload(
    traffic: pd.DataFrame,
    direction_mode: str,
    at: str | None,
) -> dict[str, object]:
    snapshot_time = _resolve_snapshot_time(at)
    snapshot_df = build_city_snapshot(traffic, snapshot_time, direction_mode=direction_mode)
    if snapshot_df.empty:
        raise HTTPException(status_code=404, detail="Tidak ada data snapshot pada waktu tersebut.")
    return {
        "snapshot_df": snapshot_df,
        "snapshot_time": snapshot_time,
        "source": "RESEARCH",
        "provider": None,
        "live_snapshot_id": None,
    }


def _build_live_snapshot_payload(
    traffic: pd.DataFrame,
    provider: str | None,
) -> dict[str, object] | None:
    parsed_provider = _parse_history_provider(provider)
    latest_rows = load_latest_live_snapshot_rows(LIVE_HISTORY_DB, provider=parsed_provider, available_only=True)
    if latest_rows.empty:
        return None
    snapshot_df, snapshot_time, snapshot_provider = build_live_snapshot_frame(latest_rows, traffic)
    if snapshot_df.empty:
        return None
    if snapshot_time is None or pd.isna(snapshot_time):
        snapshot_time = pd.to_datetime(latest_rows["fetched_at"], errors="coerce").max()

    live_snapshot_id = None
    if "snapshot_id" in snapshot_df.columns and not snapshot_df["snapshot_id"].empty:
        live_snapshot_id = int(snapshot_df["snapshot_id"].iloc[0])

    return {
        "snapshot_df": snapshot_df,
        "snapshot_time": snapshot_time,
        "source": "LIVE",
        "provider": snapshot_provider or parsed_provider,
        "live_snapshot_id": live_snapshot_id,
    }


def _resolve_snapshot_payload(
    at: str | None,
    direction: str,
    source: str | None,
    provider: str | None,
) -> tuple[str, dict[str, object]]:
    traffic = get_traffic()
    direction_mode = _parse_direction(direction)
    source_mode = _parse_snapshot_source(source)

    if source_mode == "LIVE" and at is not None:
        raise HTTPException(
            status_code=400,
            detail="source=LIVE tidak mendukung parameter at. Gunakan source=RESEARCH atau endpoint /live/history/*.",
        )

    if source_mode in {"AUTO", "LIVE"} and at is None:
        live_payload = _build_live_snapshot_payload(traffic, provider)
        if live_payload is not None:
            return direction_mode, live_payload
        if source_mode == "LIVE":
            raise HTTPException(status_code=404, detail="Belum ada latest collected live snapshot yang tersedia.")

    return direction_mode, _build_research_snapshot_payload(traffic, direction_mode, at)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/summary")
def summary() -> dict[str, object]:
    traffic = get_traffic()
    info = summarize_dataset(traffic)
    return {
        "rows": info["rows"],
        "roads": info["roads"],
        "directions": info["directions"],
        "date_start": str(info["date_start"]),
        "date_end": str(info["date_end"]),
        "coord_missing": info["coord_missing"],
    }


@app.get("/roads")
def roads() -> dict[str, object]:
    traffic = get_traffic()
    road_names = sorted(traffic["road_name"].dropna().unique().tolist())
    return {"roads": road_names, "count": len(road_names)}


@app.get("/live/providers")
def live_providers() -> dict[str, object]:
    return provider_status()


@app.get("/live/overlay")
def live_overlay(
    provider: str | None = Query(default="AUTO"),
    include_incidents: bool = Query(default=True),
    force_refresh: bool = Query(default=False),
) -> dict[str, object]:
    traffic = get_traffic()
    return fetch_live_overlay(
        traffic,
        provider=_parse_live_provider(provider),
        include_incidents=include_incidents,
        force_refresh=force_refresh,
    )


@app.get("/live/history/summary")
def live_history_summary(
    provider: str | None = Query(default=None),
    hours: int = Query(default=24, ge=1, le=168),
) -> dict[str, object]:
    return load_live_history_summary(LIVE_HISTORY_DB, provider=_parse_history_provider(provider), hours=hours)


@app.get("/live/history/latest")
def live_history_latest(
    provider: str | None = Query(default=None),
) -> dict[str, object]:
    parsed_provider = _parse_history_provider(provider)
    frame = load_latest_live_snapshot_rows(LIVE_HISTORY_DB, provider=parsed_provider, available_only=True)
    if "fetched_at" in frame.columns:
        frame["fetched_at"] = frame["fetched_at"].map(_serialize_datetime)
    return {
        "provider": parsed_provider or "ALL",
        "rows": frame.to_dict(orient="records"),
        "count": int(len(frame)),
    }


@app.get("/live/history/road/{road_name}")
def live_history_road(
    road_name: str,
    provider: str | None = Query(default=None),
    hours: int = Query(default=24, ge=1, le=336),
    limit: int = Query(default=288, ge=1, le=1000),
) -> dict[str, object]:
    traffic = get_traffic()
    if road_name not in traffic["road_name"].unique():
        raise HTTPException(status_code=404, detail="Ruas tidak ditemukan.")
    parsed_provider = _parse_history_provider(provider)
    frame = load_live_road_history(
        LIVE_HISTORY_DB,
        road_name=road_name,
        provider=parsed_provider,
        hours=hours,
        limit=limit,
    )
    if "fetched_at" in frame.columns:
        frame["fetched_at"] = frame["fetched_at"].map(_serialize_datetime)
    return {
        "road_name": road_name,
        "provider": parsed_provider or "ALL",
        "hours": int(hours),
        "count": int(len(frame)),
        "rows": frame.to_dict(orient="records"),
    }


@app.get("/snapshot")
def snapshot(
    at: str | None = Query(default=None, description="Datetime snapshot, contoh 2025-12-31T23:00:00"),
    direction: str = Query(default="BOTH"),
    source: str = Query(default="AUTO", description="AUTO memakai latest live snapshot jika tersedia, jika tidak fallback ke research dataset."),
    provider: str | None = Query(default=None, description="Filter provider live untuk source=LIVE/AUTO: HERE atau TOMTOM."),
) -> dict[str, object]:
    direction_mode, payload = _resolve_snapshot_payload(at=at, direction=direction, source=source, provider=provider)
    snapshot_df = payload["snapshot_df"]
    return {
        "snapshot_time": _serialize_datetime(payload["snapshot_time"]),
        "direction": direction_mode,
        "source": str(payload["source"]),
        "provider": payload["provider"],
        "live_snapshot_id": payload["live_snapshot_id"],
        "rows": _json_ready_records(snapshot_df),
    }


@app.get("/snapshot/compact")
def snapshot_compact(
    at: str | None = Query(default=None, description="Datetime snapshot, contoh 2025-12-31T23:00:00"),
    direction: str = Query(default="BOTH"),
    source: str = Query(default="AUTO", description="AUTO memakai latest live snapshot jika tersedia, jika tidak fallback ke research dataset."),
    provider: str | None = Query(default=None, description="Filter provider live untuk source=LIVE/AUTO: HERE atau TOMTOM."),
) -> dict[str, object]:
    direction_mode, payload = _resolve_snapshot_payload(at=at, direction=direction, source=source, provider=provider)
    snapshot_df = payload["snapshot_df"]
    return {
        "snapshot_time": _serialize_datetime(payload["snapshot_time"]),
        "direction": direction_mode,
        "source": str(payload["source"]),
        "provider": payload["provider"],
        "live_snapshot_id": payload["live_snapshot_id"],
        "summary": _snapshot_summary(snapshot_df),
        "rows": _compact_snapshot_rows(snapshot_df),
    }


@app.get("/eda/compact")
def eda_compact(
    road_name: str | None = Query(default=None, description="Ruas untuk panel EDA per ruas. Jika kosong, sistem memilih ruas default penelitian."),
    direction: str = Query(default="BOTH"),
    target: str = Query(default="vol_smp"),
    city_limit: int = Query(default=168, ge=24, le=1000, description="Jumlah titik citywide trend terakhir agar payload tetap ringkas."),
) -> dict[str, object]:
    traffic = get_traffic()
    resolved_road_name = _resolve_road_name(traffic, road_name)
    direction_mode = _parse_direction(direction)
    target_col = _parse_target(target)
    selected_series = _prepare_eda_series(traffic, resolved_road_name, direction_mode)

    dataset_payload = _summary_payload()
    citywide_trend = build_citywide_trend_frame(traffic).tail(city_limit).reset_index(drop=True)
    correlation = build_correlation_cells(traffic[["vehicle_total", "vol_smp", "avg_speed"]])
    weekday_hour = build_weekday_hour_frame(selected_series, target_col)
    hourly_distribution = build_hourly_distribution_frame(selected_series, target_col)
    descriptive_stats = build_descriptive_stats_frame(selected_series)
    notes: list[str] = []
    if selected_series.empty:
        notes.append("Ruas atau arah terpilih tidak memiliki seri waktu yang cukup untuk panel EDA per ruas.")

    return {
        "dataset": dataset_payload,
        "quality_metrics": build_eda_quality_metrics(traffic, selected_series),
        "citywide_trend": _json_ready_records(citywide_trend),
        "correlation": _json_ready_records(correlation),
        "selected_series": {
            "road_name": resolved_road_name,
            "direction": direction_mode,
            "target": target_col,
            "points": int(len(selected_series)),
        },
        "weekday_hour": _json_ready_records(weekday_hour),
        "hourly_distribution": _json_ready_records(hourly_distribution),
        "descriptive_stats": _json_ready_records(descriptive_stats),
        "notes": notes,
    }


@app.get("/road/{road_name}/series")
def road_series(
    road_name: str,
    direction: str = Query(default="BOTH"),
    limit: int | None = Query(default=None, ge=1, le=336),
) -> dict[str, object]:
    traffic = get_traffic()
    if road_name not in traffic["road_name"].unique():
        raise HTTPException(status_code=404, detail="Ruas tidak ditemukan.")
    series_df = prepare_hourly_series(traffic, road_name, direction_mode=_parse_direction(direction))
    if series_df.empty:
        raise HTTPException(status_code=404, detail="Tidak ada data untuk ruas dan arah tersebut.")
    return {
        "road_name": road_name,
        "direction": direction.upper(),
        "rows": _records(series_df, limit=limit),
    }


@app.get("/road/{road_name}/study")
def road_study(
    road_name: str,
    direction: str = Query(default="BOTH"),
    target: str = Query(default="vol_smp"),
    horizon: int = Query(default=6, ge=1, le=24),
    pmax: int = Query(default=2, ge=1, le=4),
    dmax: int = Query(default=1, ge=0, le=2),
) -> dict[str, object]:
    traffic = get_traffic()
    if road_name not in traffic["road_name"].unique():
        raise HTTPException(status_code=404, detail="Ruas tidak ditemukan.")

    direction_mode = _parse_direction(direction)
    target_col = _parse_target(target)
    series_df = prepare_model_series(traffic, road_name, direction_mode=direction_mode)
    if series_df.empty:
        raise HTTPException(status_code=404, detail="Tidak ada data untuk ruas dan arah tersebut.")

    study = run_arima_study(
        tuple(series_df["datetime"].dt.strftime("%Y-%m-%d %H:%M:%S")),
        tuple(series_df[target_col].astype(float).tolist()),
        horizon,
        pmax,
        dmax,
        pmax,
    )
    if "error" in study:
        raise HTTPException(status_code=400, detail=study["error"])

    return {
        "road_name": road_name,
        "direction": direction_mode,
        "target": target_col,
        "order": study["order"],
        "metrics": study["metrics"],
        "adf_pvalue": study["adf_pvalue"],
        "ljungbox_pvalue": study["ljungbox_pvalue"],
        "forecast": study["forecast"].to_dict(orient="records"),
        "test_predictions": study["test_predictions"].to_dict(orient="records"),
    }


@app.get("/road/{road_name}/study/compact")
def road_study_compact(
    road_name: str,
    direction: str = Query(default="BOTH"),
    target: str = Query(default="vol_smp"),
    horizon: int = Query(default=6, ge=1, le=24),
    pmax: int = Query(default=2, ge=1, le=4),
    dmax: int = Query(default=1, ge=0, le=2),
    history_limit: int = Query(default=12, ge=3, le=72),
) -> dict[str, object]:
    traffic = get_traffic()
    if road_name not in traffic["road_name"].unique():
        raise HTTPException(status_code=404, detail="Ruas tidak ditemukan.")

    direction_mode = _parse_direction(direction)
    target_col = _parse_target(target)
    series_df = prepare_model_series(traffic, road_name, direction_mode=direction_mode)
    if series_df.empty:
        raise HTTPException(status_code=404, detail="Tidak ada data untuk ruas dan arah tersebut.")

    study = run_arima_study(
        tuple(series_df["datetime"].dt.strftime("%Y-%m-%d %H:%M:%S")),
        tuple(series_df[target_col].astype(float).tolist()),
        horizon,
        pmax,
        dmax,
        pmax,
    )
    if "error" in study:
        raise HTTPException(status_code=400, detail=study["error"])

    return _compact_study_payload(
        road_name=road_name,
        direction_mode=direction_mode,
        target_col=target_col,
        series_df=series_df,
        study=study,
        history_limit=history_limit,
    )


@app.get("/v1/health", response_model=HealthResponse)
def health_v1() -> dict[str, str]:
    return health()


@app.get("/v1/summary", response_model=SummaryResponse)
def summary_v1() -> dict[str, object]:
    return summary()


@app.get("/v1/roads", response_model=RoadListResponse)
def roads_v1() -> dict[str, object]:
    return roads()


@app.get("/v1/road-centerlines")
def road_centerlines_v1(
    road_name: str | None = Query(default=None),
) -> dict[str, object]:
    traffic = get_traffic()
    selected_name = _resolve_road_name(traffic, road_name) if road_name else None
    centerlines = load_road_centerlines(Path(__file__).resolve().parent / "data")
    rows = []
    for name, record in sorted(centerlines.items()):
        if selected_name and name != selected_name:
            continue
        rows.append(
            {
                "road_name": name,
                "provider": record.get("provider"),
                "provider_name": record.get("provider_name"),
                "updated_at": record.get("updated_at"),
                "point_count": int(record.get("point_count", len(record.get("geometry", [])))),
                "geometry": record.get("geometry", []),
            }
        )
    return {"count": int(len(rows)), "rows": rows}


@app.get("/v1/live/providers", response_model=LiveProviderStatusResponse)
def live_providers_v1() -> dict[str, object]:
    return live_providers()


@app.get("/v1/live/overlay", response_model=LiveOverlayResponse)
def live_overlay_v1(
    provider: str | None = Query(default="AUTO"),
    include_incidents: bool = Query(default=True),
    force_refresh: bool = Query(default=False),
) -> dict[str, object]:
    return live_overlay(
        provider=provider,
        include_incidents=include_incidents,
        force_refresh=force_refresh,
    )


@app.get("/v1/live/history/summary", response_model=LiveHistorySummaryResponse)
def live_history_summary_v1(
    provider: str | None = Query(default=None),
    hours: int = Query(default=24, ge=1, le=168),
) -> dict[str, object]:
    return live_history_summary(provider=provider, hours=hours)


@app.get("/v1/live/history/latest", response_model=LiveHistoryLatestResponse)
def live_history_latest_v1(
    provider: str | None = Query(default=None),
) -> dict[str, object]:
    return live_history_latest(provider=provider)


@app.get("/v1/live/history/road/{road_name}", response_model=LiveRoadHistoryResponse)
def live_history_road_v1(
    road_name: str,
    provider: str | None = Query(default=None),
    hours: int = Query(default=24, ge=1, le=336),
    limit: int = Query(default=288, ge=1, le=1000),
) -> dict[str, object]:
    return live_history_road(road_name=road_name, provider=provider, hours=hours, limit=limit)


@app.get("/v1/live/history/monitor", response_model=LiveHistoryMonitorResponse)
def live_history_monitor_v1(
    provider: str | None = Query(default=None),
    hours: int = Query(default=24, ge=1, le=168),
    recent_limit: int = Query(default=8, ge=1, le=48),
    tail_lines: int = Query(default=12, ge=1, le=100),
    task_name: str = LIVE_TASK_NAME_DEFAULT,
) -> dict[str, object]:
    return build_live_scheduler_monitor(
        db_path=LIVE_HISTORY_DB,
        provider=_parse_history_provider(provider),
        hours=hours,
        recent_limit=recent_limit,
        log_path=LIVE_HISTORY_LOG,
        tail_lines=tail_lines,
        task_name=task_name,
    )


@app.get("/v1/snapshot/compact", response_model=SnapshotCompactResponse)
def snapshot_compact_v1(
    at: str | None = Query(default=None, description="Datetime snapshot, contoh 2025-12-31T23:00:00"),
    direction: str = Query(default="BOTH"),
    source: str = Query(default="AUTO"),
    provider: str | None = Query(default=None),
) -> dict[str, object]:
    return snapshot_compact(at=at, direction=direction, source=source, provider=provider)


@app.get("/v1/eda/compact", response_model=EDACompactResponse)
def eda_compact_v1(
    road_name: str | None = Query(default=None),
    direction: str = Query(default="BOTH"),
    target: str = Query(default="vol_smp"),
    city_limit: int = Query(default=168, ge=24, le=1000),
) -> dict[str, object]:
    return eda_compact(road_name=road_name, direction=direction, target=target, city_limit=city_limit)


@app.get("/v1/road/{road_name}/series", response_model=RoadSeriesResponse)
def road_series_v1(
    road_name: str,
    direction: str = Query(default="BOTH"),
    limit: int | None = Query(default=None, ge=1, le=336),
) -> dict[str, object]:
    return road_series(road_name=road_name, direction=direction, limit=limit)


@app.get("/v1/road/{road_name}/study/compact", response_model=RoadStudyCompactResponse)
def road_study_compact_v1(
    road_name: str,
    direction: str = Query(default="BOTH"),
    target: str = Query(default="vol_smp"),
    horizon: int = Query(default=6, ge=1, le=24),
    pmax: int = Query(default=2, ge=1, le=4),
    dmax: int = Query(default=1, ge=0, le=2),
    history_limit: int = Query(default=12, ge=3, le=72),
) -> dict[str, object]:
    return road_study_compact(
        road_name=road_name,
        direction=direction,
        target=target,
        horizon=horizon,
        pmax=pmax,
        dmax=dmax,
        history_limit=history_limit,
    )


@app.get("/v1/exports/ranking/latest", response_model=RoadMetricExportResponse)
def latest_ranking_export_v1(
    direction: str = Query(default="BOTH"),
    target: str = Query(default="vol_smp"),
) -> dict[str, object]:
    direction_mode = _parse_direction(direction)
    target_col = _parse_target(target)
    return _load_latest_ranking_export(direction_mode, target_col)


@app.get("/v1/exports/ranking/generate", response_model=RoadMetricExportGenerationResponse)
def generate_ranking_export_v1(
    direction: str = Query(default="BOTH"),
    target: str = Query(default="vol_smp"),
    horizon: int = Query(default=6, ge=1, le=24),
    pmax: int = Query(default=2, ge=1, le=4),
    dmax: int = Query(default=1, ge=0, le=2),
) -> dict[str, object]:
    direction_mode = _parse_direction(direction)
    target_col = _parse_target(target)
    return _generate_latest_ranking_export(direction_mode, target_col, horizon=horizon, pmax=pmax, dmax=dmax)


@app.get("/v1/exports/ranking/latest/file", include_in_schema=False)
def latest_ranking_export_file_v1(
    direction: str = Query(default="BOTH"),
    target: str = Query(default="vol_smp"),
    kind: str = Query(default="csv"),
) -> FileResponse:
    direction_mode = _parse_direction(direction)
    target_col = _parse_target(target)
    export_kind = _parse_export_kind(kind)
    path = _ranking_export_paths(direction_mode, target_col)[export_kind]
    if not path.exists():
        raise HTTPException(
            status_code=404,
            detail=(
                "File export belum tersedia. Generate dahulu lewat "
                "/v1/exports/ranking/generate atau CLI utils.research_exports."
            ),
        )

    media_types = {
        "csv": "text/csv",
        "top_csv": "text/csv",
        "json": "application/json",
        "summary_md": "text/markdown",
    }
    return FileResponse(path, media_type=media_types[export_kind], filename=path.name)


@app.get("/client/map", include_in_schema=False, response_class=HTMLResponse)
def client_map(
    at: str | None = Query(default=None),
    direction: str = Query(default="BOTH"),
    source: str = Query(default="AUTO"),
    provider: str | None = Query(default=None),
    focus_road: str | None = Query(default=None),
    view: str = Query(default="FOCUS"),
    live_provider: str | None = Query(default="OFF"),
    include_incidents: bool = Query(default=True),
    force_refresh: bool = Query(default=False),
) -> HTMLResponse:
    traffic = get_traffic()
    direction_mode, payload = _resolve_snapshot_payload(at=at, direction=direction, source=source, provider=provider)
    snapshot_df = payload["snapshot_df"]
    view_mode = _parse_map_view(view)
    focus_name = _resolve_road_name(traffic, focus_road) if view_mode == "FOCUS" else None

    overlay = None
    parsed_live_provider = _parse_live_provider(live_provider)
    if parsed_live_provider != "OFF":
        overlay = fetch_live_overlay(
            traffic,
            provider=parsed_live_provider,
            include_incidents=include_incidents,
            force_refresh=force_refresh,
        )

    content = build_city_map_html(
        snapshot_df,
        live_overlay=overlay,
        focus_road=focus_name,
        data_dir=Path(__file__).resolve().parent / "data",
    )
    return HTMLResponse(content=content)


@app.get("/client/compact", include_in_schema=False)
def compact_client() -> FileResponse:
    page = FRONTEND_DIR / "index.html"
    if not page.exists():
        page = FRONTEND_DIR / "compact_dashboard.html"
    if not page.exists():
        raise HTTPException(status_code=404, detail="Frontend compact tidak ditemukan.")
    return FileResponse(page)


@app.get("/client/mobile", include_in_schema=False)
def mobile_client() -> FileResponse:
    return compact_client()
