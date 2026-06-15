from __future__ import annotations

import copy
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from utils.road_geometry import update_road_centerlines_from_flow_items
from utils.research_data import score_color, score_status, slugify_name


_LIVE_CACHE: dict[tuple[object, ...], tuple[float, dict[str, object]]] = {}


class LiveProviderRequestError(RuntimeError):
    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


def load_live_provider_config() -> dict[str, object]:
    return {
        "default_provider": str(os.getenv("LIVE_TRAFFIC_PROVIDER", "OFF")).upper(),
        "here_api_key": str(os.getenv("HERE_API_KEY", "")).strip(),
        "tomtom_api_key": str(os.getenv("TOMTOM_API_KEY", "")).strip(),
        "timeout_seconds": int(os.getenv("LIVE_TRAFFIC_TIMEOUT_SECONDS", "15")),
        "cache_ttl_seconds": int(os.getenv("LIVE_TRAFFIC_CACHE_TTL_SECONDS", "300")),
        "bbox_padding_deg": float(os.getenv("LIVE_TRAFFIC_BBOX_PADDING_DEG", "0.015")),
        "tomtom_zoom": int(os.getenv("TOMTOM_FLOW_ZOOM", "10")),
        "tomtom_max_points": int(os.getenv("TOMTOM_LIVE_MAX_POINTS", "51")),
        "tomtom_max_workers": int(os.getenv("TOMTOM_FLOW_MAX_WORKERS", "3")),
        "max_flow_items": int(os.getenv("LIVE_TRAFFIC_MAX_FLOW_ITEMS", "200")),
        "max_incidents": int(os.getenv("LIVE_TRAFFIC_MAX_INCIDENTS", "120")),
    }


def provider_status(config: dict[str, object] | None = None) -> dict[str, object]:
    cfg = config or load_live_provider_config()
    return {
        "default_provider": cfg["default_provider"],
        "providers": {
            "HERE": bool(cfg["here_api_key"]),
            "TOMTOM": bool(cfg["tomtom_api_key"]),
        },
        "cache_ttl_seconds": int(cfg["cache_ttl_seconds"]),
        "timeout_seconds": int(cfg["timeout_seconds"]),
    }


def _normalize_provider(provider: str | None, config: dict[str, object]) -> str:
    candidate = str(provider or config["default_provider"] or "OFF").upper()
    if candidate in {"", "AUTO"}:
        candidate = str(config["default_provider"]).upper()
    return candidate if candidate in {"OFF", "HERE", "TOMTOM"} else "OFF"


def _serialize_timestamp(value: object) -> str | None:
    timestamp = pd.to_datetime(value, errors="coerce")
    if pd.isna(timestamp):
        return None
    return timestamp.strftime("%Y-%m-%d %H:%M:%S")


def _fetch_json(url: str, params: dict[str, object], timeout_seconds: int) -> dict[str, object]:
    query = urllib.parse.urlencode({key: value for key, value in params.items() if value is not None})
    request = urllib.request.Request(f"{url}?{query}", headers={"User-Agent": "JakartaTrafficResearch/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            body = exc.read().decode("utf-8", errors="ignore").strip()
            if body:
                detail = f" | {body[:240]}"
        except Exception:
            detail = ""
        raise LiveProviderRequestError(f"HTTP {exc.code}: {exc.reason}{detail}", status_code=int(exc.code)) from exc
    except urllib.error.URLError as exc:
        raise LiveProviderRequestError(f"URL Error: {exc.reason}", status_code=None) from exc


def _summarize_warning_group(prefix: str, road_names: list[str], extra: str | None = None) -> str:
    if not road_names:
        return prefix
    sample = ", ".join(road_names[:3])
    suffix = "" if len(road_names) <= 3 else f", +{len(road_names) - 3} ruas lain"
    extra_text = f" {extra}" if extra else ""
    return f"{prefix} {len(road_names)} ruas terdampak ({sample}{suffix}).{extra_text}"


def _representative_point(points: list[tuple[float, float]]) -> tuple[float | None, float | None]:
    if not points:
        return None, None
    lat = sum(point[0] for point in points) / len(points)
    lon = sum(point[1] for point in points) / len(points)
    return lat, lon


def _iter_here_points(container: object) -> list[tuple[float, float]]:
    points: list[tuple[float, float]] = []
    if isinstance(container, list):
        for item in container:
            if not isinstance(item, dict):
                continue
            lat = item.get("lat", item.get("latitude"))
            lon = item.get("lng", item.get("lon", item.get("longitude")))
            if lat is None or lon is None:
                continue
            points.append((float(lat), float(lon)))
    return points


def _extract_here_geometry(location: dict[str, object]) -> list[tuple[float, float]]:
    shape = location.get("shape")
    if isinstance(shape, dict):
        links = shape.get("links", [])
        geometry: list[tuple[float, float]] = []
        for link in links:
            if not isinstance(link, dict):
                continue
            geometry.extend(_iter_here_points(link.get("points", [])))
        return geometry
    return []


def _normalize_geojson_coords(container: object) -> list[tuple[float, float]]:
    points: list[tuple[float, float]] = []
    if not isinstance(container, (list, dict)):
        return points

    def walk(node: object) -> None:
        if isinstance(node, dict):
            lat = node.get("latitude", node.get("lat"))
            lon = node.get("longitude", node.get("lon", node.get("lng")))
            if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
                points.append((float(lat), float(lon)))
                return
            for value in node.values():
                walk(value)
        if isinstance(node, list):
            if len(node) >= 2 and all(isinstance(value, (int, float)) for value in node[:2]):
                lon, lat = float(node[0]), float(node[1])
                points.append((lat, lon))
            else:
                for child in node:
                    walk(child)

    walk(container)
    return points


def _build_local_road_lookup(traffic: pd.DataFrame) -> pd.DataFrame:
    lookup = (
        traffic.dropna(subset=["latitude", "longitude"])
        .groupby("road_name", as_index=False)
        .agg(latitude=("latitude", "first"), longitude=("longitude", "first"))
        .sort_values("road_name")
        .reset_index(drop=True)
    )
    lookup["road_key"] = lookup["road_name"].map(slugify_name)
    return lookup


def _name_similarity(candidate: str | None, road_key: str) -> float:
    if not candidate:
        return 0.0
    candidate_key = slugify_name(candidate)
    if not candidate_key or not road_key:
        return 0.0
    return pd.Series([candidate_key]).str.contains(road_key, regex=False).map(float).iloc[0] * 0.6


def _match_to_local_road(
    road_lookup: pd.DataFrame,
    provider_name: str | None,
    latitude: float | None,
    longitude: float | None,
) -> tuple[str | None, float | None]:
    if road_lookup.empty:
        return None, None

    best_name = None
    best_distance = None
    best_score = None
    for row in road_lookup.itertuples(index=False):
        name_bonus = _name_similarity(provider_name, row.road_key)
        if latitude is None or longitude is None:
            distance_score = 0.0
            distance_m = None
        else:
            lat_scale = 111_000.0
            lon_scale = 111_000.0 * 0.92
            dy = (latitude - row.latitude) * lat_scale
            dx = (longitude - row.longitude) * lon_scale
            distance_m = (dx * dx + dy * dy) ** 0.5
            distance_score = max(0.0, 1.0 - min(distance_m, 2500.0) / 2500.0)
        total_score = name_bonus + distance_score
        if best_score is None or total_score > best_score:
            best_score = total_score
            best_name = row.road_name
            best_distance = distance_m

    if best_score is not None and best_score >= 0.35:
        return best_name, best_distance
    return None, best_distance


def _score_from_speed(current_speed: float | None, free_flow_speed: float | None) -> float | None:
    if current_speed is None or free_flow_speed in (None, 0):
        return None
    ratio = max(0.0, min(1.0, current_speed / free_flow_speed))
    return round((1.0 - ratio) * 100.0, 1)


def _status_payload(score: float | None) -> tuple[str, str]:
    if score is None:
        return "Tidak diketahui", "#4a5568"
    status = score_status(score)
    return status, score_color(status)


def _dataset_bbox(traffic: pd.DataFrame, padding_deg: float) -> tuple[float, float, float, float] | None:
    mapped = traffic.dropna(subset=["latitude", "longitude"])
    if mapped.empty:
        return None
    min_lat = float(mapped["latitude"].min() - padding_deg)
    max_lat = float(mapped["latitude"].max() + padding_deg)
    min_lon = float(mapped["longitude"].min() - padding_deg)
    max_lon = float(mapped["longitude"].max() + padding_deg)
    return min_lon, min_lat, max_lon, max_lat


def _here_flow_records(
    payload: dict[str, object],
    road_lookup: pd.DataFrame,
    max_items: int,
) -> list[dict[str, object]]:
    results = payload.get("results", [])
    if not isinstance(results, list):
        return []

    records: list[dict[str, object]] = []
    for idx, item in enumerate(results[:max_items]):
        if not isinstance(item, dict):
            continue
        location = item.get("location", {})
        current_flow = item.get("currentFlow", {})
        if not isinstance(location, dict):
            location = {}
        if not isinstance(current_flow, dict):
            current_flow = {}

        geometry = _extract_here_geometry(location)
        latitude, longitude = _representative_point(geometry)
        provider_name = (
            location.get("description")
            or location.get("streetName")
            or location.get("displayName")
        )
        speed = current_flow.get("speed")
        speed_uncapped = current_flow.get("speedUncapped")
        free_flow = current_flow.get("freeFlow")
        jam_factor = current_flow.get("jamFactor")
        if jam_factor is not None:
            live_score = round(max(0.0, min(10.0, float(jam_factor))) * 10.0, 1)
        else:
            live_score = _score_from_speed(
                float(speed) if speed is not None else None,
                float(free_flow) if free_flow is not None else None,
            )
        live_status, color = _status_payload(live_score)
        matched_road, distance_m = _match_to_local_road(road_lookup, str(provider_name or ""), latitude, longitude)
        records.append(
            {
                "item_id": f"here-flow-{idx}",
                "provider": "HERE",
                "provider_name": provider_name,
                "matched_road_name": matched_road,
                "match_distance_m": round(distance_m, 1) if distance_m is not None else None,
                "latitude": latitude,
                "longitude": longitude,
                "live_speed": float(speed) if speed is not None else None,
                "live_speed_uncapped": float(speed_uncapped) if speed_uncapped is not None else None,
                "free_flow_speed": float(free_flow) if free_flow is not None else None,
                "live_score": live_score,
                "live_status": live_status,
                "color": color,
                "jam_factor": float(jam_factor) if jam_factor is not None else None,
                "traversability": current_flow.get("traversability"),
                "confidence": current_flow.get("confidence"),
                "geometry": geometry,
            }
        )
    return records


def _here_incident_records(
    payload: dict[str, object],
    road_lookup: pd.DataFrame,
    max_items: int,
) -> list[dict[str, object]]:
    results = payload.get("results", [])
    if not isinstance(results, list):
        return []

    records: list[dict[str, object]] = []
    for idx, item in enumerate(results[:max_items]):
        if not isinstance(item, dict):
            continue
        details = item.get("incidentDetails", {})
        location = item.get("location", {})
        if not isinstance(details, dict):
            details = {}
        if not isinstance(location, dict):
            location = {}
        geometry = _extract_here_geometry(location)
        latitude, longitude = _representative_point(geometry)
        summary = details.get("summary")
        if isinstance(summary, dict):
            summary_text = summary.get("value")
        else:
            summary_text = summary
        matched_road, distance_m = _match_to_local_road(road_lookup, summary_text, latitude, longitude)
        records.append(
            {
                "item_id": f"here-incident-{idx}",
                "provider": "HERE",
                "matched_road_name": matched_road,
                "match_distance_m": round(distance_m, 1) if distance_m is not None else None,
                "latitude": latitude,
                "longitude": longitude,
                "description": summary_text,
                "incident_type": details.get("type"),
                "criticality": details.get("criticality"),
                "road_closed": details.get("roadClosed"),
                "geometry": geometry,
            }
        )
    return records


def _fetch_here_overlay(
    traffic: pd.DataFrame,
    road_lookup: pd.DataFrame,
    config: dict[str, object],
    include_incidents: bool,
) -> dict[str, object]:
    api_key = str(config["here_api_key"])
    if not api_key:
        return {
            "provider": "HERE",
            "available": False,
            "error": "HERE_API_KEY belum diset.",
            "warnings": [],
            "fetched_at": None,
            "flow_items": [],
            "incident_items": [],
            "road_matches": [],
            "meta": {},
        }

    bbox = _dataset_bbox(traffic, float(config["bbox_padding_deg"]))
    if bbox is None:
        return {
            "provider": "HERE",
            "available": False,
            "error": "Dataset belum memiliki koordinat untuk query live provider.",
            "warnings": [],
            "fetched_at": None,
            "flow_items": [],
            "incident_items": [],
            "road_matches": [],
            "meta": {},
        }

    min_lon, min_lat, max_lon, max_lat = bbox
    query_in = f"bbox:{min_lon},{min_lat},{max_lon},{max_lat}"
    timeout_seconds = int(config["timeout_seconds"])
    flow_payload = _fetch_json(
        "https://data.traffic.hereapi.com/v7/flow",
        {
            "locationReferencing": "shape",
            "in": query_in,
            "apiKey": api_key,
        },
        timeout_seconds=timeout_seconds,
    )
    flow_items = _here_flow_records(flow_payload, road_lookup, int(config["max_flow_items"]))
    incident_items: list[dict[str, object]] = []
    if include_incidents:
        incident_payload = _fetch_json(
            "https://data.traffic.hereapi.com/v7/incidents",
            {
                "locationReferencing": "shape",
                "in": query_in,
                "apiKey": api_key,
            },
            timeout_seconds=timeout_seconds,
        )
        incident_items = _here_incident_records(incident_payload, road_lookup, int(config["max_incidents"]))

    return {
        "provider": "HERE",
        "available": True,
        "error": None,
        "warnings": [],
        "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "flow_items": flow_items,
        "incident_items": incident_items,
        "road_matches": _aggregate_road_matches(flow_items),
        "meta": {
            "bbox": {
                "min_lon": min_lon,
                "min_lat": min_lat,
                "max_lon": max_lon,
                "max_lat": max_lat,
            },
            "flow_count": len(flow_items),
            "incident_count": len(incident_items),
            "mode": "bbox-flow",
        },
    }


def _parse_tomtom_flow_item(
    road_name: str,
    latitude: float,
    longitude: float,
    payload: dict[str, object],
) -> dict[str, object]:
    flow_data = payload.get("flowSegmentData", {})
    if not isinstance(flow_data, dict):
        flow_data = {}
    geometry = _normalize_geojson_coords(((flow_data.get("coordinates") or {}).get("coordinate")))
    if not geometry:
        geometry = [(latitude, longitude)]
    center_lat, center_lon = _representative_point(geometry)
    current_speed = flow_data.get("currentSpeed")
    free_flow_speed = flow_data.get("freeFlowSpeed")
    live_score = _score_from_speed(
        float(current_speed) if current_speed is not None else None,
        float(free_flow_speed) if free_flow_speed is not None else None,
    )
    live_status, color = _status_payload(live_score)
    return {
        "item_id": f"tomtom-flow-{slugify_name(road_name)}",
        "provider": "TOMTOM",
        "provider_name": road_name,
        "matched_road_name": road_name,
        "match_distance_m": 0.0,
        "latitude": center_lat,
        "longitude": center_lon,
        "live_speed": float(current_speed) if current_speed is not None else None,
        "free_flow_speed": float(free_flow_speed) if free_flow_speed is not None else None,
        "current_travel_time": flow_data.get("currentTravelTime"),
        "free_flow_travel_time": flow_data.get("freeFlowTravelTime"),
        "confidence": flow_data.get("confidence"),
        "road_closure": flow_data.get("roadClosure"),
        "frc": flow_data.get("frc"),
        "live_score": live_score,
        "live_status": live_status,
        "color": color,
        "geometry": geometry,
    }


def _tomtom_incident_records(payload: dict[str, object], road_lookup: pd.DataFrame, max_items: int) -> list[dict[str, object]]:
    incidents = payload.get("incidents", [])
    if not isinstance(incidents, list):
        return []
    records: list[dict[str, object]] = []
    for idx, item in enumerate(incidents[:max_items]):
        if not isinstance(item, dict):
            continue
        properties = item.get("properties", {})
        if not isinstance(properties, dict):
            properties = {}
        geometry = _normalize_geojson_coords((item.get("geometry") or {}).get("coordinates"))
        latitude, longitude = _representative_point(geometry)
        description = None
        events = properties.get("events", [])
        if isinstance(events, list) and events:
            first_event = events[0]
            if isinstance(first_event, dict):
                raw_description = first_event.get("description")
                if isinstance(raw_description, dict):
                    description = raw_description.get("value")
                elif raw_description is not None:
                    description = str(raw_description).strip() or None
        description = description or properties.get("iconCategory")
        matched_road, distance_m = _match_to_local_road(road_lookup, description, latitude, longitude)
        records.append(
            {
                "item_id": f"tomtom-incident-{idx}",
                "provider": "TOMTOM",
                "matched_road_name": matched_road,
                "match_distance_m": round(distance_m, 1) if distance_m is not None else None,
                "latitude": latitude,
                "longitude": longitude,
                "description": description,
                "incident_type": properties.get("iconCategory"),
                "delay_seconds": properties.get("delay"),
                "geometry": geometry,
            }
        )
    return records


def _fetch_tomtom_overlay(
    traffic: pd.DataFrame,
    road_lookup: pd.DataFrame,
    config: dict[str, object],
    include_incidents: bool,
) -> dict[str, object]:
    api_key = str(config["tomtom_api_key"])
    if not api_key:
        return {
            "provider": "TOMTOM",
            "available": False,
            "error": "TOMTOM_API_KEY belum diset.",
            "warnings": [],
            "fetched_at": None,
            "flow_items": [],
            "incident_items": [],
            "road_matches": [],
            "meta": {},
        }

    bbox = _dataset_bbox(traffic, float(config["bbox_padding_deg"]))
    timeout_seconds = int(config["timeout_seconds"])
    zoom_level = int(config["tomtom_zoom"])
    road_points = road_lookup.head(int(config["tomtom_max_points"]))
    max_workers = max(1, min(int(config["tomtom_max_workers"]), len(road_points) or 1))

    def fetch_one(row: Any) -> dict[str, object]:
        payload = _fetch_json(
            f"https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/{zoom_level}/json",
            {
                "key": api_key,
                "point": f"{row.latitude},{row.longitude}",
                "unit": "kmph",
                "openLr": "false",
            },
            timeout_seconds=timeout_seconds,
        )
        return _parse_tomtom_flow_item(str(row.road_name), float(row.latitude), float(row.longitude), payload)

    flow_items: list[dict[str, object]] = []
    warnings: list[str] = []
    auth_failed_roads: list[str] = []
    request_failed_roads: list[str] = []
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(fetch_one, row): row.road_name for row in road_points.itertuples(index=False)}
        for future in as_completed(futures):
            road_name = futures[future]
            try:
                flow_items.append(future.result())
            except LiveProviderRequestError as exc:  # pragma: no cover
                if exc.status_code == 403:
                    auth_failed_roads.append(str(road_name))
                else:
                    request_failed_roads.append(str(road_name))
                    warnings.append(f"Gagal mengambil flow TomTom untuk {road_name}: {exc}")
            except Exception as exc:  # pragma: no cover
                request_failed_roads.append(str(road_name))
                warnings.append(f"Gagal mengambil flow TomTom untuk {road_name}: {exc}")

    flow_items.sort(key=lambda row: ((row.get("matched_road_name") or ""), -(row.get("live_score") or 0.0)))
    incident_items: list[dict[str, object]] = []
    incident_auth_failed = False
    if include_incidents and bbox is not None:
        min_lon, min_lat, max_lon, max_lat = bbox
        try:
            incident_payload = _fetch_json(
                "https://api.tomtom.com/traffic/services/5/incidentDetails",
                {
                    "key": api_key,
                    "bbox": f"{min_lon},{min_lat},{max_lon},{max_lat}",
                    "fields": "{incidents{type,geometry{type,coordinates},properties{iconCategory,delay,events{description}}}}",
                    "language": "id-ID",
                },
                timeout_seconds=timeout_seconds,
            )
            incident_items = _tomtom_incident_records(
                incident_payload,
                road_lookup,
                int(config["max_incidents"]),
            )
        except LiveProviderRequestError as exc:  # pragma: no cover
            if exc.status_code == 403:
                incident_auth_failed = True
            else:
                warnings.append(f"Gagal mengambil incidents TomTom: {exc}")
        except Exception as exc:  # pragma: no cover
            warnings.append(f"Gagal mengambil incidents TomTom: {exc}")

    meta: dict[str, object] = {
        "flow_count": len(flow_items),
        "incident_count": len(incident_items),
        "mode": "road-point-flow",
        "sampled_roads": int(len(road_points)),
        "max_workers": int(max_workers),
    }
    if auth_failed_roads:
        meta["auth_failed_count"] = int(len(auth_failed_roads))
    if request_failed_roads:
        meta["request_failed_count"] = int(len(request_failed_roads))
    if bbox is not None:
        meta["bbox"] = {
            "min_lon": bbox[0],
            "min_lat": bbox[1],
            "max_lon": bbox[2],
            "max_lat": bbox[3],
        }

    if auth_failed_roads and not flow_items:
        warnings = [
            _summarize_warning_group(
                "TomTom menolak request flow dengan HTTP 403.",
                auth_failed_roads,
                "Periksa akses key untuk Traffic Flow API atau rotasi key baru.",
            )
        ]
        if incident_auth_failed:
            warnings.append("TomTom juga menolak request incidents dengan HTTP 403.")
        return {
            "provider": "TOMTOM",
            "available": False,
            "error": (
                "TomTom Flow Segment Data menolak API key (HTTP 403). "
                "Key terbaca di aplikasi, tetapi tidak diizinkan untuk request ini."
            ),
            "warnings": warnings,
            "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "flow_items": [],
            "incident_items": [],
            "road_matches": [],
            "meta": meta,
        }

    if auth_failed_roads:
        warnings.insert(
            0,
            _summarize_warning_group(
                "Sebagian request flow TomTom ditolak dengan HTTP 403.",
                auth_failed_roads,
            ),
        )
    if incident_auth_failed:
        warnings.append("Request incidents TomTom ditolak dengan HTTP 403.")

    if not flow_items and warnings:
        return {
            "provider": "TOMTOM",
            "available": False,
            "error": "Tidak ada data flow TomTom yang berhasil diambil untuk ruas yang disampling.",
            "warnings": warnings[:3],
            "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "flow_items": [],
            "incident_items": incident_items,
            "road_matches": [],
            "meta": meta,
        }

    return {
        "provider": "TOMTOM",
        "available": True,
        "error": None,
        "warnings": warnings,
        "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "flow_items": flow_items,
        "incident_items": incident_items,
        "road_matches": _aggregate_road_matches(flow_items),
        "meta": meta,
    }


def _aggregate_road_matches(flow_items: list[dict[str, object]]) -> list[dict[str, object]]:
    if not flow_items:
        return []
    frame = pd.DataFrame(flow_items)
    if frame.empty:
        return []
    if "matched_road_name" not in frame.columns:
        return []
    frame = frame.dropna(subset=["matched_road_name"])
    if frame.empty:
        return []
    grouped = (
        frame.sort_values(["matched_road_name", "live_score"], ascending=[True, False])
        .groupby("matched_road_name", as_index=False)
        .agg(
            provider=("provider", "first"),
            live_speed=("live_speed", "mean"),
            free_flow_speed=("free_flow_speed", "mean"),
            live_score=("live_score", "max"),
            live_status=("live_status", "first"),
            color=("color", "first"),
            confidence=("confidence", "first"),
            provider_name=("provider_name", "first"),
        )
    )
    return grouped.sort_values("live_score", ascending=False).to_dict(orient="records")


def fetch_live_overlay(
    traffic: pd.DataFrame,
    provider: str | None = None,
    include_incidents: bool = True,
    force_refresh: bool = False,
) -> dict[str, object]:
    config = load_live_provider_config()
    resolved_provider = _normalize_provider(provider, config)
    if resolved_provider == "OFF":
        return {
            "provider": "OFF",
            "available": False,
            "error": "Live overlay dinonaktifkan. Set LIVE_TRAFFIC_PROVIDER atau pilih provider di UI.",
            "warnings": [],
            "fetched_at": None,
            "flow_items": [],
            "incident_items": [],
            "road_matches": [],
            "meta": {},
        }

    bbox = _dataset_bbox(traffic, float(config["bbox_padding_deg"]))
    cache_key = (
        resolved_provider,
        include_incidents,
        tuple(round(value, 4) for value in bbox) if bbox is not None else None,
        int(config["tomtom_max_points"]),
    )
    now = time.time()
    ttl_seconds = int(config["cache_ttl_seconds"])
    cached = _LIVE_CACHE.get(cache_key)
    if cached and not force_refresh and now - cached[0] <= ttl_seconds:
        return copy.deepcopy(cached[1])

    road_lookup = _build_local_road_lookup(traffic)
    try:
        if resolved_provider == "HERE":
            bundle = _fetch_here_overlay(traffic, road_lookup, config, include_incidents)
        else:
            bundle = _fetch_tomtom_overlay(traffic, road_lookup, config, include_incidents)
    except Exception as exc:
        bundle = {
            "provider": resolved_provider,
            "available": False,
            "error": f"Gagal mengambil live overlay dari {resolved_provider}: {exc}",
            "warnings": [],
            "fetched_at": None,
            "flow_items": [],
            "incident_items": [],
            "road_matches": [],
            "meta": {},
        }

    if bundle.get("available") and isinstance(bundle.get("flow_items"), list):
        try:
            update_road_centerlines_from_flow_items(
                bundle["flow_items"],
                data_dir=Path(__file__).resolve().parent.parent / "data",
                provider=str(bundle.get("provider") or ""),
                fetched_at=str(bundle.get("fetched_at") or ""),
            )
        except Exception as exc:  # pragma: no cover
            warnings = bundle.get("warnings", [])
            if not isinstance(warnings, list):
                warnings = []
            warnings.append(f"Gagal memperbarui cache centerline ruas: {exc}")
            bundle["warnings"] = warnings

    _LIVE_CACHE[cache_key] = (now, copy.deepcopy(bundle))
    return bundle
