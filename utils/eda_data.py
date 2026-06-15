from __future__ import annotations

import pandas as pd


CORE_TRAFFIC_COLUMNS = ["vehicle_total", "vol_smp", "avg_speed"]
WEEKDAY_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def build_eda_quality_metrics(traffic_df: pd.DataFrame, selected_series: pd.DataFrame) -> list[dict[str, object]]:
    return [
        {"metric": "Missing vehicle_total", "value": int(traffic_df["vehicle_total"].isna().sum())},
        {"metric": "Missing vol_smp", "value": int(traffic_df["vol_smp"].isna().sum())},
        {"metric": "Missing avg_speed", "value": int(traffic_df["avg_speed"].isna().sum())},
        {"metric": "Unique directions", "value": int(traffic_df["direction"].nunique())},
        {"metric": "Unique weekdays", "value": int(traffic_df["weekday"].nunique())},
        {"metric": "Selected road samples", "value": int(len(selected_series))},
    ]


def build_citywide_trend_frame(traffic_df: pd.DataFrame) -> pd.DataFrame:
    if traffic_df.empty:
        return pd.DataFrame(columns=["datetime", "vehicle_total", "vol_smp", "avg_speed"])

    return (
        traffic_df.groupby("datetime", as_index=False)
        .agg(
            vehicle_total=("vehicle_total", "sum"),
            vol_smp=("vol_smp", "sum"),
            avg_speed=("avg_speed", "mean"),
        )
        .sort_values("datetime")
        .reset_index(drop=True)
    )


def build_correlation_cells(frame: pd.DataFrame) -> pd.DataFrame:
    numeric_cols = [col for col in CORE_TRAFFIC_COLUMNS if col in frame.columns]
    if not numeric_cols:
        return pd.DataFrame(columns=["x", "y", "value"])

    corr = frame[numeric_cols].corr(numeric_only=True).fillna(0.0)
    rows: list[dict[str, object]] = []
    for y_name in corr.index.tolist():
        for x_name in corr.columns.tolist():
            rows.append(
                {
                    "x": x_name,
                    "y": y_name,
                    "value": float(corr.loc[y_name, x_name]),
                }
            )
    return pd.DataFrame(rows, columns=["x", "y", "value"])


def build_weekday_hour_frame(series_df: pd.DataFrame, target_col: str) -> pd.DataFrame:
    if series_df.empty or target_col not in series_df.columns:
        return pd.DataFrame(columns=["weekday", "hour", "value"])

    work = series_df.copy()
    work["weekday"] = pd.Categorical(work["datetime"].dt.day_name(), categories=WEEKDAY_ORDER, ordered=True)
    work["hour"] = work["datetime"].dt.hour.astype(int)
    return (
        work.groupby(["weekday", "hour"], observed=False)[target_col]
        .mean()
        .reset_index(name="value")
        .sort_values(["weekday", "hour"])
        .assign(weekday=lambda df: df["weekday"].astype(str))
        .reset_index(drop=True)
    )


def build_hourly_distribution_frame(series_df: pd.DataFrame, target_col: str) -> pd.DataFrame:
    if series_df.empty or target_col not in series_df.columns:
        return pd.DataFrame(columns=["hour", "count", "min", "q1", "median", "q3", "max", "mean"])

    work = series_df.copy()
    work["hour"] = work["datetime"].dt.hour.astype(int)
    grouped = (
        work.groupby("hour")[target_col]
        .agg(
            count="count",
            min="min",
            q1=lambda s: float(s.quantile(0.25)),
            median="median",
            q3=lambda s: float(s.quantile(0.75)),
            max="max",
            mean="mean",
        )
        .reset_index()
        .sort_values("hour")
        .reset_index(drop=True)
    )
    grouped["count"] = grouped["count"].astype(int)
    return grouped


def build_descriptive_stats_frame(series_df: pd.DataFrame) -> pd.DataFrame:
    numeric_cols = [col for col in CORE_TRAFFIC_COLUMNS if col in series_df.columns]
    if not numeric_cols:
        return pd.DataFrame(columns=["metric", "count", "mean", "std", "min", "q25", "median", "q75", "max"])

    describe = series_df[numeric_cols].describe().transpose().reset_index().rename(columns={"index": "metric"})
    rename_map = {
        "25%": "q25",
        "50%": "median",
        "75%": "q75",
    }
    describe = describe.rename(columns=rename_map)
    expected_cols = ["metric", "count", "mean", "std", "min", "q25", "median", "q75", "max"]
    for col in expected_cols:
        if col not in describe.columns:
            describe[col] = pd.NA
    return describe[expected_cols]
