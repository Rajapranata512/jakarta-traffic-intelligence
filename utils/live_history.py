from __future__ import annotations

import argparse
import json
import os
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd

from utils.env_loader import load_local_env
from utils.live_traffic import fetch_live_overlay
from utils.research_data import load_master_traffic


DEFAULT_DB_NAME = "live_traffic_history.sqlite"
DEFAULT_FAILURE_DEDUP_MINUTES = 30


load_local_env()


def default_live_history_db(data_dir: str | Path = "data") -> Path:
    return Path(data_dir) / DEFAULT_DB_NAME


def init_live_history_db(db_path: str | Path) -> Path:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS live_snapshots (
                snapshot_id INTEGER PRIMARY KEY AUTOINCREMENT,
                fetched_at TEXT NOT NULL,
                provider TEXT NOT NULL,
                available INTEGER NOT NULL,
                include_incidents INTEGER NOT NULL,
                flow_count INTEGER NOT NULL,
                incident_count INTEGER NOT NULL,
                road_match_count INTEGER NOT NULL,
                error_text TEXT,
                warnings_json TEXT NOT NULL,
                meta_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS live_road_matches (
                snapshot_id INTEGER NOT NULL,
                road_name TEXT NOT NULL,
                provider TEXT,
                provider_name TEXT,
                live_speed REAL,
                free_flow_speed REAL,
                live_score REAL,
                live_status TEXT,
                color TEXT,
                confidence_json TEXT,
                PRIMARY KEY (snapshot_id, road_name),
                FOREIGN KEY (snapshot_id) REFERENCES live_snapshots(snapshot_id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS live_incidents (
                snapshot_id INTEGER NOT NULL,
                item_id TEXT,
                matched_road_name TEXT,
                latitude REAL,
                longitude REAL,
                description TEXT,
                incident_type TEXT,
                delay_seconds REAL,
                FOREIGN KEY (snapshot_id) REFERENCES live_snapshots(snapshot_id)
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_live_snapshots_provider_time "
            "ON live_snapshots(provider, fetched_at DESC)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_live_matches_road "
            "ON live_road_matches(road_name, snapshot_id DESC)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_live_incidents_snapshot "
            "ON live_incidents(snapshot_id)"
        )
    return path


def _normalize_fetched_at(value: object) -> str:
    timestamp = pd.to_datetime(value, errors="coerce")
    if pd.isna(timestamp):
        timestamp = pd.Timestamp.now()
    return timestamp.strftime("%Y-%m-%d %H:%M:%S")


def _dedup_failure_window_minutes() -> int:
    raw_value = str(os.getenv("LIVE_HISTORY_DEDUP_FAILURE_MINUTES", str(DEFAULT_FAILURE_DEDUP_MINUTES))).strip()
    try:
        return max(0, int(raw_value))
    except ValueError:
        return DEFAULT_FAILURE_DEDUP_MINUTES


def _find_recent_duplicate_failure(
    conn: sqlite3.Connection,
    *,
    provider: str,
    error_text: str,
    include_incidents: bool,
    flow_count: int,
    incident_count: int,
    road_match_count: int,
) -> dict[str, Any] | None:
    dedup_minutes = _dedup_failure_window_minutes()
    if dedup_minutes <= 0:
        return None

    since = (datetime.now() - timedelta(minutes=dedup_minutes)).strftime("%Y-%m-%d %H:%M:%S")
    row = conn.execute(
        """
        SELECT snapshot_id, fetched_at, provider, available, include_incidents,
               flow_count, incident_count, road_match_count, error_text
        FROM live_snapshots
        WHERE provider = ?
          AND available = 0
          AND include_incidents = ?
          AND flow_count = ?
          AND incident_count = ?
          AND road_match_count = ?
          AND error_text = ?
          AND fetched_at >= ?
        ORDER BY snapshot_id DESC
        LIMIT 1
        """,
        (
            provider,
            1 if include_incidents else 0,
            int(flow_count),
            int(incident_count),
            int(road_match_count),
            error_text,
            since,
        ),
    ).fetchone()
    if row is None:
        return None
    columns = [
        "snapshot_id",
        "fetched_at",
        "provider",
        "available",
        "include_incidents",
        "flow_count",
        "incident_count",
        "road_match_count",
        "error_text",
    ]
    return dict(zip(columns, row))


def persist_live_overlay(
    overlay: dict[str, object],
    db_path: str | Path,
    include_incidents: bool = True,
) -> dict[str, object]:
    path = init_live_history_db(db_path)
    fetched_at = _normalize_fetched_at(overlay.get("fetched_at"))
    provider = str(overlay.get("provider") or "UNKNOWN")
    road_matches = overlay.get("road_matches", [])
    if not isinstance(road_matches, list):
        road_matches = []
    incident_items = overlay.get("incident_items", [])
    if not isinstance(incident_items, list):
        incident_items = []
    warnings = overlay.get("warnings", [])
    if not isinstance(warnings, list):
        warnings = []
    meta = overlay.get("meta", {})
    if not isinstance(meta, dict):
        meta = {}
    available = bool(overlay.get("available"))
    flow_count = int(meta.get("flow_count", len(overlay.get("flow_items", []) or [])))
    incident_count = int(meta.get("incident_count", len(incident_items)))
    road_match_count = int(len(road_matches))
    error_text = overlay.get("error")

    with sqlite3.connect(path) as conn:
        duplicate_failure = None
        if not available and isinstance(error_text, str) and error_text.strip():
            duplicate_failure = _find_recent_duplicate_failure(
                conn,
                provider=provider,
                error_text=error_text,
                include_incidents=include_incidents,
                flow_count=flow_count,
                incident_count=incident_count,
                road_match_count=road_match_count,
            )
        if duplicate_failure is not None:
            return {
                "db_path": str(path),
                "snapshot_id": int(duplicate_failure["snapshot_id"]),
                "provider": provider,
                "fetched_at": duplicate_failure["fetched_at"],
                "available": False,
                "flow_count": flow_count,
                "incident_count": incident_count,
                "road_match_count": road_match_count,
                "error": error_text,
                "deduplicated": True,
            }

        cursor = conn.execute(
            """
            INSERT INTO live_snapshots (
                fetched_at,
                provider,
                available,
                include_incidents,
                flow_count,
                incident_count,
                road_match_count,
                error_text,
                warnings_json,
                meta_json,
                created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                fetched_at,
                provider,
                1 if available else 0,
                1 if include_incidents else 0,
                flow_count,
                incident_count,
                road_match_count,
                error_text,
                json.dumps(warnings, ensure_ascii=False),
                json.dumps(meta, ensure_ascii=False),
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
        snapshot_id = int(cursor.lastrowid)

        if road_matches:
            conn.executemany(
                """
                INSERT OR REPLACE INTO live_road_matches (
                    snapshot_id,
                    road_name,
                    provider,
                    provider_name,
                    live_speed,
                    free_flow_speed,
                    live_score,
                    live_status,
                    color,
                    confidence_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        snapshot_id,
                        item.get("matched_road_name"),
                        item.get("provider"),
                        item.get("provider_name"),
                        item.get("live_speed"),
                        item.get("free_flow_speed"),
                        item.get("live_score"),
                        item.get("live_status"),
                        item.get("color"),
                        json.dumps(item.get("confidence"), ensure_ascii=False),
                    )
                    for item in road_matches
                    if item.get("matched_road_name")
                ],
            )

        if incident_items:
            conn.executemany(
                """
                INSERT INTO live_incidents (
                    snapshot_id,
                    item_id,
                    matched_road_name,
                    latitude,
                    longitude,
                    description,
                    incident_type,
                    delay_seconds
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        snapshot_id,
                        item.get("item_id"),
                        item.get("matched_road_name"),
                        item.get("latitude"),
                        item.get("longitude"),
                        item.get("description"),
                        str(item.get("incident_type")) if item.get("incident_type") is not None else None,
                        item.get("delay_seconds"),
                    )
                    for item in incident_items
                ],
            )

        conn.commit()

    return {
        "db_path": str(path),
        "snapshot_id": snapshot_id,
        "provider": provider,
        "fetched_at": fetched_at,
        "available": available,
        "flow_count": flow_count,
        "incident_count": incident_count,
        "road_match_count": road_match_count,
        "error": error_text,
        "deduplicated": False,
    }


def collect_live_snapshot(
    data_dir: str | Path = "data",
    db_path: str | Path | None = None,
    provider: str | None = None,
    include_incidents: bool = True,
    force_refresh: bool = True,
) -> dict[str, object]:
    traffic = load_master_traffic(str(data_dir))
    overlay = fetch_live_overlay(
        traffic,
        provider=provider,
        include_incidents=include_incidents,
        force_refresh=force_refresh,
    )
    stored = persist_live_overlay(
        overlay,
        db_path=db_path or default_live_history_db(data_dir),
        include_incidents=include_incidents,
    )
    return {
        "overlay": overlay,
        "stored": stored,
    }


def _query_frame(
    db_path: str | Path,
    sql: str,
    params: tuple[object, ...] = (),
) -> pd.DataFrame:
    path = init_live_history_db(db_path)
    with sqlite3.connect(path) as conn:
        return pd.read_sql_query(sql, conn, params=params)


def load_live_history_summary(
    db_path: str | Path,
    provider: str | None = None,
    hours: int = 24,
) -> dict[str, object]:
    path = init_live_history_db(db_path)
    since = (datetime.now() - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
    provider_filter = ""
    params: list[object] = []
    if provider and provider.upper() != "AUTO":
        provider_filter = "WHERE provider = ?"
        params.append(provider.upper())

    total_df = _query_frame(
        path,
        f"SELECT COUNT(*) AS count FROM live_snapshots {provider_filter}",
        tuple(params),
    )
    last_day_filter = "WHERE fetched_at >= ?"
    last_day_params: list[object] = [since]
    if provider and provider.upper() != "AUTO":
        last_day_filter += " AND provider = ?"
        last_day_params.append(provider.upper())
    last_day_df = _query_frame(
        path,
        f"SELECT COUNT(*) AS count FROM live_snapshots {last_day_filter}",
        tuple(last_day_params),
    )
    latest_df = _query_frame(
        path,
        (
            "SELECT snapshot_id, fetched_at, provider, available, flow_count, incident_count, "
            "road_match_count, error_text FROM live_snapshots "
            + (provider_filter + " " if provider_filter else "")
            + "ORDER BY snapshot_id DESC LIMIT 1"
        ),
        tuple(params),
    )

    latest: dict[str, Any] = {}
    if not latest_df.empty:
        latest = latest_df.iloc[0].to_dict()

    return {
        "db_path": str(path),
        "provider": provider.upper() if provider else "ALL",
        "total_snapshots": int(total_df.iloc[0]["count"]) if not total_df.empty else 0,
        "snapshots_last_window": int(last_day_df.iloc[0]["count"]) if not last_day_df.empty else 0,
        "window_hours": int(hours),
        "latest_snapshot_id": int(latest["snapshot_id"]) if latest else None,
        "latest_fetched_at": latest.get("fetched_at"),
        "latest_provider": latest.get("provider"),
        "latest_available": bool(latest["available"]) if latest else None,
        "latest_flow_count": int(latest["flow_count"]) if latest else 0,
        "latest_incident_count": int(latest["incident_count"]) if latest else 0,
        "latest_road_match_count": int(latest["road_match_count"]) if latest else 0,
        "latest_error": latest.get("error_text") if latest else None,
    }


def load_recent_live_snapshots(
    db_path: str | Path,
    provider: str | None = None,
    limit: int = 48,
) -> pd.DataFrame:
    path = init_live_history_db(db_path)
    sql = (
        "SELECT snapshot_id, fetched_at, provider, available, flow_count, incident_count, "
        "road_match_count, error_text "
        "FROM live_snapshots "
    )
    params: list[object] = []
    if provider and provider.upper() != "AUTO":
        sql += "WHERE provider = ? "
        params.append(provider.upper())
    sql += "ORDER BY snapshot_id DESC LIMIT ?"
    params.append(int(limit))
    frame = _query_frame(path, sql, tuple(params))
    if frame.empty:
        return frame
    frame["available"] = frame["available"].astype(bool)
    return frame


def load_latest_live_snapshot_rows(
    db_path: str | Path,
    provider: str | None = None,
    available_only: bool = True,
) -> pd.DataFrame:
    path = init_live_history_db(db_path)
    latest_sql = "SELECT snapshot_id, fetched_at, provider FROM live_snapshots"
    params: list[object] = []
    conditions: list[str] = []
    if available_only:
        conditions.append("available = 1")
    if provider and provider.upper() != "AUTO":
        conditions.append("provider = ?")
        params.append(provider.upper())
    if conditions:
        latest_sql += " WHERE " + " AND ".join(conditions)
    latest_sql += " ORDER BY snapshot_id DESC LIMIT 1"
    latest_df = _query_frame(path, latest_sql, tuple(params))
    if latest_df.empty:
        return pd.DataFrame()

    snapshot_id = int(latest_df.iloc[0]["snapshot_id"])
    fetched_at = latest_df.iloc[0]["fetched_at"]
    provider_name = latest_df.iloc[0]["provider"]
    rows = _query_frame(
        path,
        """
        SELECT
            road_name AS matched_road_name,
            provider,
            provider_name,
            live_speed,
            free_flow_speed,
            live_score,
            live_status,
            color
        FROM live_road_matches
        WHERE snapshot_id = ?
        ORDER BY live_score DESC, road_name ASC
        """,
        (snapshot_id,),
    )
    if rows.empty:
        return rows
    rows["fetched_at"] = fetched_at
    rows["snapshot_id"] = snapshot_id
    rows["snapshot_provider"] = provider_name
    return rows


def load_live_road_history(
    db_path: str | Path,
    road_name: str,
    provider: str | None = None,
    hours: int = 24,
    limit: int = 288,
) -> pd.DataFrame:
    path = init_live_history_db(db_path)
    since = (datetime.now() - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
    sql = """
        SELECT
            s.snapshot_id,
            s.fetched_at,
            s.provider AS snapshot_provider,
            m.road_name AS matched_road_name,
            m.provider,
            m.provider_name,
            m.live_speed,
            m.free_flow_speed,
            m.live_score,
            m.live_status,
            m.color
        FROM live_road_matches m
        JOIN live_snapshots s ON s.snapshot_id = m.snapshot_id
        WHERE m.road_name = ?
          AND s.fetched_at >= ?
    """
    params: list[object] = [road_name, since]
    if provider and provider.upper() != "AUTO":
        sql += " AND s.provider = ?"
        params.append(provider.upper())
    sql += " ORDER BY s.snapshot_id DESC LIMIT ?"
    params.append(int(limit))
    frame = _query_frame(path, sql, tuple(params))
    if frame.empty:
        return frame
    frame["fetched_at"] = pd.to_datetime(frame["fetched_at"], errors="coerce")
    return frame.sort_values("fetched_at")


def collect_live_snapshot_cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Koleksi snapshot live overlay dan simpan ke histori SQLite.")
    parser.add_argument("--data-dir", default="data")
    parser.add_argument("--db-path", default="")
    parser.add_argument("--provider", default="AUTO")
    parser.add_argument("--include-incidents", action="store_true")
    parser.add_argument("--force-refresh", action="store_true")
    args = parser.parse_args(argv)

    result = collect_live_snapshot(
        data_dir=args.data_dir,
        db_path=args.db_path or None,
        provider=args.provider,
        include_incidents=bool(args.include_incidents),
        force_refresh=bool(args.force_refresh),
    )
    print(json.dumps(result["stored"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(collect_live_snapshot_cli())
