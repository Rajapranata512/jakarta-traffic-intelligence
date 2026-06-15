from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

import pandas as pd

from utils.research_data import load_master_traffic, prepare_hourly_series
from utils.research_models import run_arima_study


def _serialize_value(value: object) -> object:
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if pd.isna(value):
        return None
    if hasattr(value, "item"):
        return value.item()
    return value


def prepare_model_series(
    traffic: pd.DataFrame,
    road_name: str,
    direction_mode: str = "BOTH",
) -> pd.DataFrame:
    series_df = prepare_hourly_series(traffic, road_name, direction_mode=direction_mode)
    if series_df.empty:
        return series_df
    series_df = series_df.set_index("datetime").asfreq("h")
    series_df[["vehicle_total", "vol_smp", "avg_speed"]] = series_df[
        ["vehicle_total", "vol_smp", "avg_speed"]
    ].interpolate(limit_direction="both")
    return series_df.reset_index()


def classify_forecast_quality(mape: float | None) -> str | None:
    if mape is None or pd.isna(mape):
        return None
    if mape <= 10:
        return "Sangat baik"
    if mape <= 20:
        return "Baik"
    if mape <= 50:
        return "Cukup"
    return "Lemah"


def build_road_metrics_ranking(
    traffic: pd.DataFrame,
    direction_mode: str = "BOTH",
    target_col: str = "vol_smp",
    horizon: int = 6,
    pmax: int = 2,
    dmax: int = 1,
    road_names: list[str] | None = None,
) -> pd.DataFrame:
    roads = road_names or sorted(traffic["road_name"].dropna().unique().tolist())
    rows: list[dict[str, object]] = []

    for road_name in roads:
        series_df = prepare_model_series(traffic, road_name, direction_mode=direction_mode)
        if series_df.empty:
            rows.append(
                {
                    "road_name": road_name,
                    "direction": direction_mode,
                    "target": target_col,
                    "observations": 0,
                    "train_size": 0,
                    "test_size": 0,
                    "order_text": "-",
                    "error_message": "Data ruas tidak tersedia.",
                }
            )
            continue

        study = run_arima_study(
            tuple(series_df["datetime"].dt.strftime("%Y-%m-%d %H:%M:%S").tolist()),
            tuple(series_df[target_col].astype(float).tolist()),
            horizon,
            pmax,
            dmax,
            pmax,
        )

        base_row = {
            "road_name": road_name,
            "direction": direction_mode,
            "target": target_col,
            "observations": int(len(series_df)),
            "latest_datetime": _serialize_value(series_df["datetime"].iloc[-1]),
            "latest_actual": _serialize_value(series_df[target_col].iloc[-1]),
        }

        if "error" in study:
            base_row.update(
                {
                    "train_size": 0,
                    "test_size": 0,
                    "order_text": "-",
                    "error_message": study["error"],
                }
            )
            rows.append(base_row)
            continue

        order = tuple(int(v) for v in study["order"])
        metrics = study["metrics"]
        forecast_df = study["forecast"]
        adf_pvalue = _serialize_value(study["adf_pvalue"])
        ljungbox_pvalue = _serialize_value(study["ljungbox_pvalue"])
        base_row.update(
            {
                "train_size": int(study["train_size"]),
                "test_size": int(study["test_size"]),
                "order_text": f"ARIMA{order}",
                "forecast_mean": _serialize_value(forecast_df["forecast"].mean()),
                "forecast_peak": _serialize_value(forecast_df["forecast"].max()),
                "mae": _serialize_value(metrics["mae"]),
                "mse": _serialize_value(metrics["mse"]),
                "rmse": _serialize_value(metrics["rmse"]),
                "mape": _serialize_value(metrics["mape"]),
                "adf_pvalue": adf_pvalue,
                "ljungbox_pvalue": ljungbox_pvalue,
                "stationary_flag": bool(adf_pvalue is not None and adf_pvalue <= 0.05),
                "residual_ok_flag": bool(ljungbox_pvalue is not None and ljungbox_pvalue > 0.05),
                "forecast_quality": classify_forecast_quality(metrics["mape"]),
                "error_message": None,
            }
        )
        rows.append(base_row)

    ranking = pd.DataFrame(rows)
    valid = ranking["error_message"].isna()
    for metric in ["rmse", "mae", "mape"]:
        rank_col = f"{metric}_rank"
        ranking[rank_col] = pd.NA
        ranking.loc[valid, rank_col] = (
            ranking.loc[valid, metric].rank(method="min", ascending=True).astype("Int64")
        )

    ranking["composite_rank"] = pd.NA
    if valid.any():
        ranking.loc[valid, "composite_score"] = ranking.loc[valid, ["rmse_rank", "mae_rank", "mape_rank"]].astype(float).mean(axis=1)
        ranking.loc[valid, "composite_rank"] = (
            ranking.loc[valid, "composite_score"].rank(method="min", ascending=True).astype("Int64")
        )

    sort_cols = ["composite_rank", "mape_rank", "rmse_rank", "road_name"]
    ranking = ranking.sort_values(sort_cols, na_position="last").reset_index(drop=True)
    return ranking


def build_export_payload(
    ranking: pd.DataFrame,
    direction_mode: str,
    target_col: str,
) -> dict[str, object]:
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    rows = [{key: _serialize_value(value) for key, value in record.items()} for record in ranking.to_dict(orient="records")]
    top_5 = [record for record in rows if record.get("error_message") is None][:5]
    return {
        "generated_at": generated_at,
        "direction": direction_mode,
        "target": target_col,
        "road_count": int(len(ranking)),
        "valid_models": int(ranking["error_message"].isna().sum()),
        "error_count": int(ranking["error_message"].notna().sum()),
        "rows": rows,
        "top_5": top_5,
    }


def render_summary_markdown(payload: dict[str, object]) -> str:
    def esc(value: object) -> str:
        text = str(value)
        return text.replace("|", "\\|")

    top_rows = payload["top_5"]
    lines = [
        "# Ringkasan Hasil Bab 4",
        "",
        f"- Waktu generate: `{payload['generated_at']}`",
        f"- Arah analisis: `{payload['direction']}`",
        f"- Target: `{payload['target']}`",
        f"- Jumlah ruas: `{payload['road_count']}`",
        f"- Model valid: `{payload['valid_models']}`",
        f"- Error model: `{payload['error_count']}`",
        "",
        "## 5 Ruas Terbaik",
        "",
        "| Rank | Ruas | Order | RMSE | MAE | MAPE | Kualitas |",
        "| --- | --- | --- | ---: | ---: | ---: | --- |",
    ]
    for row in top_rows:
        lines.append(
            f"| {esc(row.get('composite_rank', '-'))} | {esc(row['road_name'])} | {esc(row.get('order_text', '-'))} | "
            f"{esc(row.get('rmse', '-'))} | {esc(row.get('mae', '-'))} | {esc(row.get('mape', '-'))} | {esc(row.get('forecast_quality', '-'))} |"
        )
    lines.extend(
        [
            "",
            "## Interpretasi",
            "",
            "Gunakan tabel CSV utama untuk membandingkan seluruh ruas. Bagian ini dapat dipindahkan langsung ke Bab 4 sebagai tabel ranking performa model.",
        ]
    )
    return "\n".join(lines)


def export_bab4_tables(
    data_dir: str | Path = "data",
    output_dir: str | Path = "exports/latest",
    direction_mode: str = "BOTH",
    target_col: str = "vol_smp",
    horizon: int = 6,
    pmax: int = 2,
    dmax: int = 1,
    road_names: list[str] | None = None,
) -> dict[str, object]:
    traffic = load_master_traffic(str(data_dir))
    ranking = build_road_metrics_ranking(
        traffic=traffic,
        direction_mode=direction_mode,
        target_col=target_col,
        horizon=horizon,
        pmax=pmax,
        dmax=dmax,
        road_names=road_names,
    )
    payload = build_export_payload(ranking, direction_mode=direction_mode, target_col=target_col)

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    stem = f"road_metrics_{direction_mode.lower()}_{target_col}"

    csv_path = output_path / f"{stem}.csv"
    json_path = output_path / f"{stem}.json"
    top_csv_path = output_path / f"{stem}_top5.csv"
    summary_md_path = output_path / f"{stem}_summary.md"

    ranking.to_csv(csv_path, index=False)
    ranking.head(5).to_csv(top_csv_path, index=False)
    with json_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)
    summary_md_path.write_text(render_summary_markdown(payload), encoding="utf-8")

    return {
        "csv_path": str(csv_path),
        "json_path": str(json_path),
        "top_csv_path": str(top_csv_path),
        "summary_md_path": str(summary_md_path),
        "rows": int(len(ranking)),
        "valid_models": int(ranking["error_message"].isna().sum()),
        "error_count": int(ranking["error_message"].notna().sum()),
    }


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Export tabel ranking performa per ruas untuk Bab 4.")
    parser.add_argument("--data-dir", default="data")
    parser.add_argument("--output-dir", default="exports/latest")
    parser.add_argument("--direction", default="BOTH", choices=["BOTH", "INBOUND", "OUTBOUND"])
    parser.add_argument("--target", default="vol_smp", choices=["vol_smp", "vehicle_total"])
    parser.add_argument("--horizon", type=int, default=6)
    parser.add_argument("--pmax", type=int, default=2)
    parser.add_argument("--dmax", type=int, default=1)
    parser.add_argument("--limit-roads", type=int, default=0)
    parser.add_argument("--road", action="append", dest="roads")
    return parser


def main() -> None:
    parser = build_arg_parser()
    args = parser.parse_args()

    traffic = load_master_traffic(args.data_dir)
    road_names = args.roads
    if not road_names and args.limit_roads:
        road_names = sorted(traffic["road_name"].dropna().unique().tolist())[: args.limit_roads]

    result = export_bab4_tables(
        data_dir=args.data_dir,
        output_dir=args.output_dir,
        direction_mode=args.direction,
        target_col=args.target,
        horizon=args.horizon,
        pmax=args.pmax,
        dmax=args.dmax,
        road_names=road_names,
    )
    print(f"CSV path      : {result['csv_path']}")
    print(f"JSON path     : {result['json_path']}")
    print(f"Top CSV path  : {result['top_csv_path']}")
    print(f"Summary path  : {result['summary_md_path']}")
    print(f"Rows exported : {result['rows']}")
    print(f"Valid models  : {result['valid_models']}")
    print(f"Errors        : {result['error_count']}")


if __name__ == "__main__":
    main()
