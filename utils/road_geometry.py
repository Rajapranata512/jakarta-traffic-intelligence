from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def default_road_centerline_path(data_dir: str | Path = "data") -> Path:
    return Path(data_dir) / "road_centerlines.json"


def normalize_geometry_points(geometry: object) -> list[list[float]]:
    points: list[list[float]] = []
    if not isinstance(geometry, list):
        return points

    for item in geometry:
        if not isinstance(item, (list, tuple)) or len(item) < 2:
            continue
        try:
            lat = float(item[0])
            lon = float(item[1])
        except (TypeError, ValueError):
            continue
        if points and abs(points[-1][0] - lat) < 1e-9 and abs(points[-1][1] - lon) < 1e-9:
            continue
        points.append([lat, lon])
    return points if len(points) >= 2 else []


def representative_geometry_point(geometry: list[list[float]] | list[tuple[float, float]]) -> list[float] | None:
    normalized = normalize_geometry_points(list(geometry))
    if not normalized:
        return None
    midpoint = normalized[len(normalized) // 2]
    return [float(midpoint[0]), float(midpoint[1])]


def geometry_bounds(geometries: list[list[list[float]]]) -> list[list[float]] | None:
    points = [point for geometry in geometries for point in normalize_geometry_points(geometry)]
    if not points:
        return None
    latitudes = [point[0] for point in points]
    longitudes = [point[1] for point in points]
    return [[min(latitudes), min(longitudes)], [max(latitudes), max(longitudes)]]


def point_bounds(latitude: float, longitude: float, lat_pad: float = 0.012, lon_pad: float = 0.016) -> list[list[float]]:
    return [
        [float(latitude) - lat_pad, float(longitude) - lon_pad],
        [float(latitude) + lat_pad, float(longitude) + lon_pad],
    ]


def load_road_centerlines(data_dir: str | Path = "data") -> dict[str, dict[str, object]]:
    path = default_road_centerline_path(data_dir)
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)

    roads = payload.get("roads", payload) if isinstance(payload, dict) else {}
    if not isinstance(roads, dict):
        return {}

    centerlines: dict[str, dict[str, object]] = {}
    for road_name, record in roads.items():
        if not isinstance(record, dict):
            continue
        geometry = normalize_geometry_points(record.get("geometry"))
        if not geometry:
            continue
        centerlines[str(road_name)] = {
            "road_name": str(road_name),
            "provider": record.get("provider"),
            "provider_name": record.get("provider_name"),
            "updated_at": record.get("updated_at"),
            "point_count": int(record.get("point_count", len(geometry))),
            "geometry": geometry,
        }
    return centerlines


def save_road_centerlines(centerlines: dict[str, dict[str, object]], data_dir: str | Path = "data") -> Path:
    path = default_road_centerline_path(data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "roads": {
            road_name: {
                "road_name": road_name,
                "provider": record.get("provider"),
                "provider_name": record.get("provider_name"),
                "updated_at": record.get("updated_at"),
                "point_count": int(record.get("point_count", len(record.get("geometry", [])))),
                "geometry": normalize_geometry_points(record.get("geometry", [])),
            }
            for road_name, record in sorted(centerlines.items())
            if normalize_geometry_points(record.get("geometry", []))
        }
    }
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
    return path


def update_road_centerlines_from_flow_items(
    flow_items: list[dict[str, object]],
    data_dir: str | Path = "data",
    provider: str | None = None,
    fetched_at: str | None = None,
) -> dict[str, dict[str, object]]:
    centerlines = load_road_centerlines(data_dir)
    changed = False

    for item in flow_items:
        if not isinstance(item, dict):
            continue
        road_name = item.get("matched_road_name")
        if not road_name:
            continue
        geometry = normalize_geometry_points(item.get("geometry", []))
        if not geometry:
            continue

        current = centerlines.get(str(road_name))
        current_size = int(current.get("point_count", len(current.get("geometry", [])))) if current else 0
        should_replace = current is None or len(geometry) > current_size
        if not should_replace and current and fetched_at and current.get("updated_at") != fetched_at:
            should_replace = len(geometry) >= current_size
        if not should_replace:
            continue

        centerlines[str(road_name)] = {
            "road_name": str(road_name),
            "provider": item.get("provider") or provider,
            "provider_name": item.get("provider_name"),
            "updated_at": fetched_at,
            "point_count": len(geometry),
            "geometry": geometry,
        }
        changed = True

    if changed:
        save_road_centerlines(centerlines, data_dir=data_dir)
    return centerlines


def resolve_snapshot_centerlines(
    snapshot_df: pd.DataFrame,
    live_overlay: dict[str, object] | None = None,
    data_dir: str | Path = "data",
) -> dict[str, list[list[float]]]:
    cache = load_road_centerlines(data_dir)
    if live_overlay and live_overlay.get("available"):
        flow_items = live_overlay.get("flow_items", [])
        if isinstance(flow_items, list):
            cache = update_road_centerlines_from_flow_items(
                flow_items,
                data_dir=data_dir,
                provider=str(live_overlay.get("provider") or ""),
                fetched_at=str(live_overlay.get("fetched_at") or ""),
            )

    road_names = snapshot_df["road_name"].dropna().astype(str).unique().tolist() if "road_name" in snapshot_df.columns else []
    return {
        road_name: normalize_geometry_points(cache.get(road_name, {}).get("geometry", []))
        for road_name in road_names
        if normalize_geometry_points(cache.get(road_name, {}).get("geometry", []))
    }
