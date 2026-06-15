# JSON Contract v1

Dokumen ini mendefinisikan kontrak respons yang stabil untuk integrasi frontend, mobile, atau client pihak ketiga.

## Prinsip

- gunakan endpoint dengan prefix `/v1`
- anggap field dan tipe pada versi ini stabil
- perubahan breaking harus masuk ke versi baru, misalnya `/v2`

## Endpoint inti

### `GET /v1/summary`

Respons:

```json
{
  "rows": 506459,
  "roads": 51,
  "directions": 2,
  "date_start": "2025-01-01 00:00:00",
  "date_end": "2025-08-04 23:00:00",
  "coord_missing": []
}
```

### `GET /v1/roads`

Respons:

```json
{
  "roads": ["Antasari", "Balikpapan"],
  "count": 2
}
```

### `GET /v1/snapshot/compact`

Query penting:
- `direction: BOTH|INBOUND|OUTBOUND`
- `source: AUTO|LIVE|RESEARCH`
- `provider: HERE|TOMTOM|null`
- `at: string|null`

Aturan:
- `source=AUTO` memakai latest collected live snapshot jika tersedia, jika tidak fallback ke dataset penelitian
- `source=LIVE` memakai latest collected live snapshot
- `source=RESEARCH` memakai snapshot historis dari dataset penelitian
- `source=LIVE` tidak boleh digabung dengan `at`

Field utama:
- `snapshot_time: string`
- `direction: string`
- `source: string`
- `provider: string|null`
- `live_snapshot_id: integer|null`
- `summary.total_roads: integer`
- `summary.mapped_roads: integer`
- `summary.total_vehicle: number`
- `summary.mean_speed: number`
- `summary.status_counts: object<string, integer>`
- `summary.top_congestion: object`
- `rows: array`

Setiap elemen `rows`:
- `road_name: string`
- `vehicle_total: number|null`
- `vol_smp: number|null`
- `avg_speed: number|null`
- `congestion_score: number|null`
- `status: string`
- `latitude: number|null`
- `longitude: number|null`
- `provider: string|null`
- `provider_name: string|null`
- `free_flow_speed: number|null`
- `snapshot_provider: string|null`
- `snapshot_id: integer|null`
- `fetched_at: string|null`

### `GET /v1/eda/compact`

Query penting:
- `road_name: string|null`
- `direction: BOTH|INBOUND|OUTBOUND`
- `target: vol_smp|vehicle_total`
- `city_limit: integer`

Field utama:
- `dataset: object`
- `quality_metrics: array`
- `citywide_trend: array`
- `correlation: array`
- `selected_series: object`
- `weekday_hour: array`
- `hourly_distribution: array`
- `descriptive_stats: array`
- `notes: string[]`

Field `dataset` mengikuti struktur `GET /v1/summary`.

Setiap elemen `quality_metrics`:
- `metric: string`
- `value: integer|number|string`

Setiap elemen `citywide_trend`:
- `datetime: string|null`
- `vehicle_total: number|null`
- `vol_smp: number|null`
- `avg_speed: number|null`

Setiap elemen `correlation`:
- `x: string`
- `y: string`
- `value: number`

Field `selected_series`:
- `road_name: string`
- `direction: string`
- `target: string`
- `points: integer`

Setiap elemen `weekday_hour`:
- `weekday: string`
- `hour: integer`
- `value: number|null`

Setiap elemen `hourly_distribution`:
- `hour: integer`
- `count: integer`
- `min: number|null`
- `q1: number|null`
- `median: number|null`
- `q3: number|null`
- `max: number|null`
- `mean: number|null`

Setiap elemen `descriptive_stats`:
- `metric: string`
- `count: number|null`
- `mean: number|null`
- `std: number|null`
- `min: number|null`
- `q25: number|null`
- `median: number|null`
- `q75: number|null`
- `max: number|null`

### `GET /v1/road/{road_name}/series`

Setiap elemen `rows`:
- `datetime: string|null`
- `vehicle_total: number|null`
- `vol_smp: number|null`
- `avg_speed: number|null`

### `GET /v1/road/{road_name}/study/compact`

Field utama:
- `road_name: string`
- `direction: string`
- `target: string`
- `order: integer[]`
- `train_size: integer`
- `test_size: integer`
- `metrics: object`
- `diagnostics: object`
- `latest_actual: object`
- `recent_actuals: array`
- `holdout_tail: array`
- `forecast: array`
- `forecast_summary: object`

### `GET /v1/exports/ranking/latest`

Field utama:
- `generated_at: string`
- `direction: string`
- `target: string`
- `road_count: integer`
- `valid_models: integer`
- `error_count: integer`
- `rows: array`
- `top_5: array`

Setiap elemen `rows`:
- `road_name: string`
- `direction: string`
- `target: string`
- `observations: integer`
- `train_size: integer`
- `test_size: integer`
- `order_text: string`
- `latest_datetime: string|null`
- `latest_actual: number|null`
- `forecast_mean: number|null`
- `forecast_peak: number|null`
- `mae: number|null`
- `mse: number|null`
- `rmse: number|null`
- `mape: number|null`
- `adf_pvalue: number|null`
- `ljungbox_pvalue: number|null`
- `stationary_flag: boolean|null`
- `residual_ok_flag: boolean|null`
- `forecast_quality: string|null`
- `rmse_rank: integer|null`
- `mae_rank: integer|null`
- `mape_rank: integer|null`
- `composite_score: number|null`
- `composite_rank: integer|null`
- `error_message: string|null`

### `GET /v1/live/providers`

Field utama:
- `default_provider: string`
- `providers: object<string, boolean>`
- `cache_ttl_seconds: integer`
- `timeout_seconds: integer`

### `GET /v1/live/overlay`

Field utama:
- `provider: string`
- `available: boolean`
- `error: string|null`
- `warnings: string[]`
- `fetched_at: string|null`
- `flow_items: array`
- `incident_items: array`
- `road_matches: array`
- `meta: object`

Setiap elemen `flow_items`:
- `item_id: string`
- `provider: string`
- `provider_name: string|null`
- `matched_road_name: string|null`
- `match_distance_m: number|null`
- `latitude: number|null`
- `longitude: number|null`
- `live_speed: number|null`
- `free_flow_speed: number|null`
- `live_score: number|null`
- `live_status: string|null`
- `color: string|null`
- `confidence: any`
- `geometry: [lat, lon][]`

Setiap elemen `road_matches`:
- `matched_road_name: string`
- `provider: string`
- `provider_name: string|null`
- `live_speed: number|null`
- `free_flow_speed: number|null`
- `live_score: number|null`
- `live_status: string|null`
- `color: string|null`
- `confidence: any`

## Catatan integrasi

- gunakan `direction` hanya dengan nilai `BOTH`, `INBOUND`, atau `OUTBOUND`
- gunakan `target` hanya dengan nilai `vol_smp` atau `vehicle_total`
- endpoint ranking membutuhkan file export terbaru; jika belum ada, jalankan:

```powershell
python -m utils.research_exports --direction BOTH --target vol_smp
```
