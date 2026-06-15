from __future__ import annotations

import math
from pathlib import Path

import folium
import pandas as pd

from utils.research_data import score_color
from utils.road_geometry import (
    geometry_bounds,
    point_bounds,
    representative_geometry_point,
    resolve_snapshot_centerlines,
)

STATUS_STYLES: dict[str, dict[str, str]] = {
    "Lancar": {
        "core": "#2f855a",
        "halo": "rgba(134, 239, 172, 0.45)",
        "sheen": "rgba(240, 253, 244, 0.72)",
    },
    "Padat": {
        "core": "#dd6b20",
        "halo": "rgba(253, 224, 71, 0.42)",
        "sheen": "rgba(255, 247, 237, 0.7)",
    },
    "Macet": {
        "core": "#c53030",
        "halo": "rgba(252, 165, 165, 0.42)",
        "sheen": "rgba(254, 242, 242, 0.72)",
    },
}


def _format_number(value: object, digits: int = 1) -> str:
    numeric = pd.to_numeric(pd.Series([value]), errors="coerce").iloc[0]
    if pd.isna(numeric):
        return "-"
    return f"{float(numeric):,.{digits}f}"


def _road_corridor_style(
    status: str,
    fallback_color: str,
    *,
    is_focus_road: bool,
    has_focus_selection: bool,
) -> dict[str, object]:
    palette = STATUS_STYLES.get(status, {})
    base_weight = 17 if is_focus_road else 13
    halo_weight = 13 if is_focus_road else 10
    core_weight = 9 if is_focus_road else 6
    sheen_weight = 3 if is_focus_road else 2
    if has_focus_selection and not is_focus_road:
        base_weight -= 2
        halo_weight -= 2
        core_weight -= 1
        sheen_weight = 1

    return {
        "base_color": "#1f2937",
        "base_weight": max(base_weight, 8),
        "base_opacity": 0.34 if is_focus_road else (0.22 if not has_focus_selection else 0.18),
        "halo_color": palette.get("halo", "rgba(148, 163, 184, 0.28)"),
        "halo_weight": max(halo_weight, 6),
        "halo_opacity": 0.94 if is_focus_road else (0.8 if not has_focus_selection else 0.62),
        "sheen_color": palette.get("sheen", "rgba(255, 255, 255, 0.55)"),
        "sheen_weight": max(sheen_weight, 1),
        "sheen_opacity": 0.7 if is_focus_road else (0.5 if not has_focus_selection else 0.32),
        "core_color": palette.get("core", fallback_color or "#4a5568"),
        "core_weight": max(core_weight, 4),
        "core_opacity": 0.98 if is_focus_road else (0.94 if not has_focus_selection else 0.78),
    }


def _add_road_corridor(
    city_map: folium.Map,
    geometry: list[list[float]],
    *,
    status: str,
    fallback_color: str,
    is_focus_road: bool,
    has_focus_selection: bool,
    tooltip: str,
    popup_html: str,
) -> None:
    style = _road_corridor_style(
        status,
        fallback_color,
        is_focus_road=is_focus_road,
        has_focus_selection=has_focus_selection,
    )
    common_options = {
        "locations": geometry,
        "line_cap": "round",
        "line_join": "round",
        "smooth_factor": 1.1,
    }
    folium.PolyLine(
        color=style["base_color"],
        weight=style["base_weight"],
        opacity=style["base_opacity"],
        **common_options,
    ).add_to(city_map)
    folium.PolyLine(
        color=style["halo_color"],
        weight=style["halo_weight"],
        opacity=style["halo_opacity"],
        **common_options,
    ).add_to(city_map)
    folium.PolyLine(
        color=style["sheen_color"],
        weight=style["sheen_weight"],
        opacity=style["sheen_opacity"],
        **common_options,
    ).add_to(city_map)
    folium.PolyLine(
        color=style["core_color"],
        weight=style["core_weight"],
        opacity=style["core_opacity"],
        tooltip=tooltip,
        popup=folium.Popup(popup_html, max_width=360),
        **common_options,
    ).add_to(city_map)


def build_city_map(
    snapshot: pd.DataFrame,
    live_overlay: dict[str, object] | None = None,
    focus_road: str | None = None,
    data_dir: str | Path = "data",
) -> folium.Map:
    mapped = snapshot.dropna(subset=["latitude", "longitude"]).copy()
    if mapped.empty:
        return folium.Map(location=[-6.2, 106.8], zoom_start=11, tiles="CartoDB positron")

    centerline_map = resolve_snapshot_centerlines(mapped, live_overlay=live_overlay, data_dir=data_dir)
    geometry_list = [geometry for geometry in centerline_map.values() if len(geometry) >= 2]

    focus_row = mapped[mapped["road_name"] == focus_road].head(1) if focus_road else pd.DataFrame()
    focus_name = str(focus_row["road_name"].iloc[0]) if not focus_row.empty else None
    focus_geometry = centerline_map.get(focus_name or "", [])
    focus_bounds = geometry_bounds([focus_geometry]) if len(focus_geometry) >= 2 else None
    if focus_bounds is None and focus_name:
        focus_bounds = point_bounds(float(focus_row["latitude"].iloc[0]), float(focus_row["longitude"].iloc[0]))

    bounds = focus_bounds or geometry_bounds(geometry_list)
    if bounds:
        center = [
            (bounds[0][0] + bounds[1][0]) / 2.0,
            (bounds[0][1] + bounds[1][1]) / 2.0,
        ]
    else:
        center = [float(mapped["latitude"].mean()), float(mapped["longitude"].mean())]

    city_map = folium.Map(location=center, zoom_start=14 if focus_name else 11, tiles="OpenStreetMap")
    if bounds:
        city_map.fit_bounds(bounds, padding=(18, 18))

    if live_overlay and live_overlay.get("available"):
        incident_items = live_overlay.get("incident_items", [])
        if isinstance(incident_items, list):
            for item in incident_items[:120]:
                if not isinstance(item, dict):
                    continue
                geometry = item.get("geometry") or []
                popup = (
                    f"<b>{item.get('provider')} incident</b><br>"
                    f"Matched road: {item.get('matched_road_name') or '-'}<br>"
                    f"Type: {item.get('incident_type') or '-'}<br>"
                    f"Description: {item.get('description') or '-'}"
                )
                if isinstance(geometry, list) and len(geometry) >= 2:
                    folium.PolyLine(
                        locations=geometry,
                        color="#c53030",
                        weight=3,
                        opacity=0.8,
                        tooltip=f"{item.get('provider')} incident",
                        popup=folium.Popup(popup, max_width=360),
                    ).add_to(city_map)
                elif item.get("latitude") is not None and item.get("longitude") is not None:
                    folium.Marker(
                        location=[item["latitude"], item["longitude"]],
                        tooltip=f"{item.get('provider')} incident",
                        popup=folium.Popup(popup, max_width=360),
                        icon=folium.Icon(color="red", icon="info-sign"),
                    ).add_to(city_map)

    label_candidates = (
        mapped.sort_values(["congestion_score", "road_name"], ascending=[False, True]).head(10)["road_name"].tolist()
    )
    labeled_roads: set[str] = set()

    if focus_name and not focus_row.empty:
        focus_color = focus_row["color"].iloc[0] if "color" in focus_row.columns else "#1d4ed8"
        focus_lat = float(focus_row["latitude"].iloc[0])
        focus_lon = float(focus_row["longitude"].iloc[0])
        focus_label_point = representative_geometry_point(focus_geometry) or [focus_lat, focus_lon]
        if len(focus_geometry) >= 2:
            folium.PolyLine(
                locations=focus_geometry,
                color="rgba(15, 23, 42, 0.14)",
                weight=24,
                opacity=0.75,
                line_cap="round",
                line_join="round",
                smooth_factor=1.1,
                tooltip=f"Koridor fokus: {focus_name}",
            ).add_to(city_map)
            folium.PolyLine(
                locations=focus_geometry,
                color="rgba(255, 255, 255, 0.88)",
                weight=3,
                opacity=0.84,
                dash_array="12 14",
                line_cap="round",
                line_join="round",
                smooth_factor=1.1,
            ).add_to(city_map)
        else:
            folium.Circle(
                location=[focus_lat, focus_lon],
                radius=900,
                color=focus_color,
                fill=True,
                fill_color=focus_color,
                fill_opacity=0.08,
                opacity=0.65,
                weight=2,
                dash_array="6 8",
                tooltip=f"Kawasan fokus: {focus_name}",
            ).add_to(city_map)
        folium.Marker(
            location=focus_label_point,
            icon=folium.DivIcon(
                html=(
                    "<div style='font-size:12px;font-weight:700;"
                    "background:rgba(255,255,255,0.92);padding:3px 8px;"
                    "border:2px solid rgba(31,41,55,0.22);border-radius:10px;"
                    "box-shadow:0 2px 8px rgba(15,23,42,0.18);white-space:nowrap;'>"
                    f"{focus_name}"
                    "</div>"
                )
            ),
        ).add_to(city_map)
        labeled_roads.add(focus_name)

    for row in mapped.itertuples(index=False):
        color = getattr(row, "color", None) or score_color(str(getattr(row, "status", "")))
        status = str(getattr(row, "status", ""))
        road_name = str(row.road_name)
        congestion_score = 0.0 if pd.isna(getattr(row, "congestion_score", math.nan)) else float(row.congestion_score)
        is_focus_road = focus_name is not None and road_name == focus_name
        popup = (
            f"<b>{road_name}</b><br>"
            f"Status: {status or '-'}<br>"
            f"Congestion score: {_format_number(getattr(row, 'congestion_score', None), 1)}<br>"
            f"Jumlah kendaraan: {_format_number(getattr(row, 'vehicle_total', None), 0)}<br>"
            f"VOL_SMP: {_format_number(getattr(row, 'vol_smp', None), 1)}<br>"
            f"Avg speed: {_format_number(getattr(row, 'avg_speed', None), 1)} km/h"
        )
        provider_name = getattr(row, "provider_name", None)
        provider = getattr(row, "provider", None) or getattr(row, "snapshot_provider", None)
        free_flow = getattr(row, "free_flow_speed", None)
        if provider or provider_name or free_flow is not None:
            popup += (
                "<br>"
                f"Provider: {provider or '-'}<br>"
                f"Provider road: {provider_name or '-'}<br>"
                f"Free flow: {_format_number(free_flow, 1)} km/h"
            )

        geometry = centerline_map.get(road_name, [])
        if len(geometry) >= 2:
            _add_road_corridor(
                city_map,
                geometry,
                status=status,
                fallback_color=color,
                is_focus_road=is_focus_road,
                has_focus_selection=focus_name is not None,
                tooltip=f"{road_name}: {status or '-'}",
                popup_html=popup,
            )

            label_point = representative_geometry_point(geometry)
            if label_point is not None and (is_focus_road or road_name in label_candidates) and road_name not in labeled_roads:
                folium.Marker(
                    location=label_point,
                    icon=folium.DivIcon(
                        html=(
                            "<div style='font-size:11px;font-weight:700;"
                            "background:rgba(255,255,255,0.9);padding:2px 6px;"
                            f"border:{'2px' if is_focus_road else '1px'} solid rgba(31,41,55,0.18);"
                            "border-radius:8px;white-space:nowrap;'>"
                            f"{road_name}"
                            "</div>"
                        )
                    ),
                ).add_to(city_map)
                labeled_roads.add(road_name)
            continue

        folium.CircleMarker(
            location=[float(row.latitude), float(row.longitude)],
            radius=(10 if is_focus_road else 5.5) + congestion_score / 28.0,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.96 if is_focus_road else 0.62,
            opacity=0.98 if is_focus_road else 0.75,
            weight=2 if is_focus_road else 1,
            tooltip=f"{road_name}: {getattr(row, 'status', '-')}",
            popup=folium.Popup(popup, max_width=320),
        ).add_to(city_map)
        if (is_focus_road or road_name in label_candidates) and road_name not in labeled_roads:
            folium.Marker(
                location=[float(row.latitude), float(row.longitude)],
                icon=folium.DivIcon(
                    html=(
                        "<div style='font-size:11px;font-weight:700;"
                        "background:rgba(255,255,255,0.9);padding:2px 6px;"
                        f"border:{'2px' if is_focus_road else '1px'} solid rgba(31,41,55,0.18);"
                        "border-radius:8px;white-space:nowrap;'>"
                        f"{road_name}"
                        "</div>"
                    )
                ),
            ).add_to(city_map)
            labeled_roads.add(road_name)

    return city_map


def build_city_map_html(
    snapshot: pd.DataFrame,
    live_overlay: dict[str, object] | None = None,
    focus_road: str | None = None,
    data_dir: str | Path = "data",
) -> str:
    return build_city_map(snapshot, live_overlay=live_overlay, focus_road=focus_road, data_dir=data_dir)._repr_html_()
