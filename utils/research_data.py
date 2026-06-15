from __future__ import annotations

import difflib
import glob
import os
import re
from typing import Iterable

import numpy as np
import pandas as pd


CSV_RENAME_MAP = {
    "Jumlah MC": "mc_count",
    "Jumlah LV": "lv_count",
    "Jumlah HV": "hv_count",
    "Jumlah Kendaraan": "vehicle_total",
    "VOL_SMP": "vol_smp",
    "VOLₛₘₚ": "vol_smp",
    "VOLâ‚›â‚˜â‚š": "vol_smp",
    "AVG_SPD": "avg_speed",
}

COORD_OVERRIDES = {
    "Antasari": "Jl. Pangeran Antasari",
    "Balikpapan": "Jl. Balik Papan",
    "Bundaran Senayan": "Jl. Jenderal Sudirman (Bundaran Senayan)",
    "Cilandak": "Jl. Raya Cilandak KKO",
    "Ciputat": "Jl. Ciputat Raya",
    "Danau Sunter Barat": "Jl. Danau Sunter Barat",
    "Hankam": "Jl. Raya Mabes Hankam",
    "Joglo": "Jl. Joglo Raya",
    "Kalimalang": "Jl. Raya Kalimalang",
    "Karet": "Jl. Jenderal Sudirman (Karet)",
    "Kemanggisan": "Jl. Kemanggisan Utama Raya",
    "KH Abdullah Syafei": "Jl. K.H. Abdullah Syafei",
    "Lenteng Agung": "Jl. Lenteng Agung Raya",
    "Lenteng Agung | UI": "Jl. Lenteng Agung / UI",
    "Lenteng Agung | YPS": "Jl. Lenteng Agung YPS",
    "Medan Merdeka": "Jl. Medan Merdeka Barat",
    "Pasar Minggu": "Jl. Raya Pasar Minggu",
    "Prof. DR. Satrio": "Jl. Prof. DR. Satrio",
    "RS Fatmawati": "Jl. RS Fatmawati",
    "Raya Bogor": "Jl. Raya Bogor",
    "Raya Bogor | Ciracas": "Jl. Raya Bogor / Ciracas",
    "Raya Casablanca": "Jl. Raya Casablanca",
    "Salemba": "Jl. Salemba Raya",
    "Ujung Menteng": "Jl. Raya Bekasi",
    "Veteran": "Jl. RC Veteran Raya",
}

SCORE_LABELS = [
    (70.0, "Macet"),
    (40.0, "Padat"),
    (0.0, "Lancar"),
]


def slugify_name(value: str) -> str:
    text = str(value).lower()
    text = text.replace("|", " ").replace("/", " ").replace("&", " ")
    text = re.sub(r"\(.*?\)", " ", text)
    text = re.sub(r"\bjl\.?\b|\bjln\.?\b|\bjalan\b", " ", text)
    text = re.sub(r"\braya\b|\bbarat\b|\butama\b|\btegalan\b", " ", text)
    text = re.sub(r"\brc\b|\bmabes\b|\bdeptan\b|\bpasar rebo\b", " ", text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def score_status(score: float) -> str:
    for threshold, label in SCORE_LABELS:
        if score >= threshold:
            return label
    return "Lancar"


def score_color(status: str) -> str:
    return {
        "Macet": "#c53030",
        "Padat": "#dd6b20",
        "Lancar": "#2f855a",
    }.get(status, "#4a5568")


def _best_coord_match(road_name: str, coord_names: Iterable[str]) -> str | None:
    if road_name in COORD_OVERRIDES:
        return COORD_OVERRIDES[road_name]

    target = slugify_name(road_name)
    scored: list[tuple[float, str]] = []
    target_tokens = set(target.split())

    for coord_name in coord_names:
        candidate = slugify_name(coord_name)
        candidate_tokens = set(candidate.split())
        ratio = difflib.SequenceMatcher(None, target, candidate).ratio()
        overlap = len(target_tokens & candidate_tokens) / max(len(target_tokens), 1)
        score = ratio * 0.6 + overlap * 0.4
        scored.append((score, coord_name))

    scored.sort(reverse=True)
    best_score, best_name = scored[0]
    return best_name if best_score >= 0.72 else None


def load_coordinate_lookup(data_dir: str = "data") -> pd.DataFrame:
    coords_path = os.path.join(data_dir, "coords_jakarta.csv")
    coords = pd.read_csv(coords_path)
    coords = coords.rename(columns={"lokasi": "coord_location"})
    coords["coord_key"] = coords["coord_location"].map(slugify_name)
    return coords


def load_master_traffic(data_dir: str = "data") -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    coords = load_coordinate_lookup(data_dir)
    coord_names = coords["coord_location"].tolist()
    master_path = os.path.join(data_dir, "master_traffic.csv")

    if os.path.exists(master_path):
        frame = pd.read_csv(master_path, parse_dates=["datetime"])
        frame = frame.rename(columns=CSV_RENAME_MAP)
        if "location" not in frame.columns and "road_name" in frame.columns:
            frame["location"] = frame["road_name"]
        if "road_name" not in frame.columns and "location" in frame.columns:
            frame["road_name"] = frame["location"].astype(str)
        frame["road_key"] = frame["road_name"].map(slugify_name)
        frame["source_file"] = os.path.basename(master_path)
        frames.append(frame)
    else:
        for path in sorted(glob.glob(os.path.join(data_dir, "*.csv"))):
            base_name = os.path.basename(path).lower()
            if base_name in {"coords_jakarta.csv", "master_traffic.csv"}:
                continue

            frame = pd.read_csv(path, parse_dates=["datetime"])
            frame = frame.rename(columns=CSV_RENAME_MAP)
            frame["road_name"] = frame["location"].astype(str)
            frame["road_key"] = frame["road_name"].map(slugify_name)
            frame["source_file"] = os.path.basename(path)
            frames.append(frame)

    if not frames:
        raise FileNotFoundError("Tidak ada file CSV lalu lintas di folder data/.")

    traffic = pd.concat(frames, ignore_index=True)
    numeric_cols = [
        "mc_count",
        "lv_count",
        "hv_count",
        "vehicle_total",
        "vol_smp",
        "avg_speed",
    ]
    for col in numeric_cols:
        traffic[col] = pd.to_numeric(traffic[col], errors="coerce")

    traffic["direction"] = traffic["direction"].astype(str).str.upper()
    road_coord_map = {
        road_name: _best_coord_match(road_name, coord_names)
        for road_name in traffic["road_name"].dropna().unique().tolist()
    }
    traffic["coord_location"] = traffic["road_name"].map(road_coord_map)
    traffic = traffic.drop(columns=["latitude", "longitude"], errors="ignore")
    traffic = traffic.merge(
        coords[["coord_location", "latitude", "longitude"]],
        on="coord_location",
        how="left",
    )
    traffic["date"] = traffic["datetime"].dt.date
    traffic["hour"] = traffic["datetime"].dt.hour
    traffic["weekday"] = traffic["datetime"].dt.day_name()
    traffic["month"] = traffic["datetime"].dt.month_name()
    traffic["has_coordinate"] = traffic["latitude"].notna() & traffic["longitude"].notna()
    return traffic.sort_values(["datetime", "road_name", "direction"]).reset_index(drop=True)


def aggregate_by_road_and_time(
    traffic: pd.DataFrame,
    direction_mode: str = "BOTH",
) -> pd.DataFrame:
    work = traffic.copy()
    if direction_mode != "BOTH":
        work = work[work["direction"] == direction_mode]

    grouped = (
        work.groupby(["road_name", "datetime"], as_index=False)
        .agg(
            vehicle_total=("vehicle_total", "sum"),
            vol_smp=("vol_smp", "sum"),
            avg_speed=("avg_speed", "mean"),
            latitude=("latitude", "first"),
            longitude=("longitude", "first"),
        )
        .sort_values(["road_name", "datetime"])
    )
    return grouped


def build_city_snapshot(
    traffic: pd.DataFrame,
    snapshot_time: pd.Timestamp,
    direction_mode: str = "BOTH",
) -> pd.DataFrame:
    aggregated = aggregate_by_road_and_time(traffic, direction_mode=direction_mode)
    snapshot = aggregated[aggregated["datetime"] == snapshot_time].copy()
    if snapshot.empty:
        return snapshot

    baselines = aggregated.groupby("road_name").agg(
        vol_p50=("vol_smp", lambda s: float(s.quantile(0.50))),
        vol_p90=("vol_smp", lambda s: float(s.quantile(0.90))),
        speed_p15=("avg_speed", lambda s: float(s.quantile(0.15))),
        speed_p85=("avg_speed", lambda s: float(s.quantile(0.85))),
    )
    snapshot = snapshot.merge(baselines, on="road_name", how="left")

    vol_den = (snapshot["vol_p90"] - snapshot["vol_p50"]).replace(0, np.nan)
    speed_den = (snapshot["speed_p85"] - snapshot["speed_p15"]).replace(0, np.nan)

    snapshot["volume_score"] = (
        (snapshot["vol_smp"] - snapshot["vol_p50"]) / vol_den
    ).fillna(0.0).clip(0.0, 1.0)
    snapshot["speed_score"] = (
        (snapshot["speed_p85"] - snapshot["avg_speed"]) / speed_den
    ).fillna(0.0).clip(0.0, 1.0)
    snapshot["congestion_score"] = (
        100.0 * (0.55 * snapshot["speed_score"] + 0.45 * snapshot["volume_score"])
    ).round(1)
    snapshot["status"] = snapshot["congestion_score"].map(score_status)
    snapshot["color"] = snapshot["status"].map(score_color)
    return snapshot.sort_values(["congestion_score", "road_name"], ascending=[False, True])


def prepare_hourly_series(
    traffic: pd.DataFrame,
    road_name: str,
    direction_mode: str = "BOTH",
) -> pd.DataFrame:
    work = traffic[traffic["road_name"] == road_name].copy()
    if direction_mode != "BOTH":
        work = work[work["direction"] == direction_mode]

    if work.empty:
        return pd.DataFrame(columns=["datetime", "vehicle_total", "vol_smp", "avg_speed"])

    series = (
        work.groupby("datetime", as_index=False)
        .agg(
            vehicle_total=("vehicle_total", "sum"),
            vol_smp=("vol_smp", "sum"),
            avg_speed=("avg_speed", "mean"),
        )
        .sort_values("datetime")
    )
    return series


def summarize_dataset(traffic: pd.DataFrame) -> dict[str, object]:
    coord_missing = sorted(
        traffic.loc[~traffic["has_coordinate"], "road_name"].dropna().unique().tolist()
    )
    return {
        "rows": int(len(traffic)),
        "roads": int(traffic["road_name"].nunique()),
        "directions": int(traffic["direction"].nunique()),
        "date_start": traffic["datetime"].min(),
        "date_end": traffic["datetime"].max(),
        "coord_missing": coord_missing,
    }
