from __future__ import annotations

import numpy as np
import pandas as pd

from utils.research_data import score_color


def build_live_snapshot_frame(latest_rows: pd.DataFrame, traffic: pd.DataFrame) -> tuple[pd.DataFrame, pd.Timestamp | None, str | None]:
    if latest_rows.empty:
        return pd.DataFrame(), None, None

    coord_lookup = (
        traffic[["road_name", "latitude", "longitude"]]
        .dropna(subset=["latitude", "longitude"])
        .drop_duplicates(subset=["road_name"])
    )

    snapshot = latest_rows.rename(
        columns={
            "matched_road_name": "road_name",
            "live_status": "status",
            "live_score": "congestion_score",
        }
    ).copy()
    snapshot["congestion_score"] = pd.to_numeric(snapshot["congestion_score"], errors="coerce")
    snapshot["avg_speed"] = pd.to_numeric(snapshot["live_speed"], errors="coerce")
    snapshot["vehicle_total"] = np.nan
    snapshot["vol_smp"] = np.nan
    snapshot["fetched_at"] = pd.to_datetime(snapshot["fetched_at"], errors="coerce")
    snapshot = snapshot.merge(coord_lookup, on="road_name", how="left")
    snapshot["color"] = snapshot["color"].fillna(snapshot["status"].map(score_color)).fillna("#4a5568")
    snapshot = snapshot.sort_values(["congestion_score", "road_name"], ascending=[False, True]).reset_index(drop=True)

    live_time = snapshot["fetched_at"].max() if "fetched_at" in snapshot.columns else None
    live_provider = None
    if "snapshot_provider" in snapshot.columns and not snapshot["snapshot_provider"].empty:
        live_provider = str(snapshot["snapshot_provider"].iloc[0])

    return snapshot, live_time, live_provider
