# API Ringkas untuk Frontend dan Mobile

Project ini sekarang memiliki endpoint ringkas agar aplikasi frontend atau mobile tidak perlu menarik payload besar dari endpoint studi penuh.

## Endpoint baru

### `GET /snapshot/compact`

Tujuan:
- mengambil snapshot kota terbaru atau pada waktu tertentu
- memuat metrik inti untuk peta dan kartu ringkasan
- mendukung mode `live-first` agar frontend dapat langsung menampilkan kondisi kota terkini yang konsisten dengan tujuan real-time web mapping pada penelitian

Contoh:

```text
GET /snapshot/compact
GET /snapshot/compact?direction=INBOUND
GET /snapshot/compact?source=LIVE&provider=TOMTOM
GET /snapshot/compact?at=2025-08-04T23:00:00&direction=BOTH&source=RESEARCH
```

Parameter penting:
- `direction`: `BOTH`, `INBOUND`, `OUTBOUND`
- `source`: `AUTO`, `LIVE`, `RESEARCH`
- `provider`: `HERE` atau `TOMTOM` untuk filter latest live snapshot
- `at`: hanya relevan untuk snapshot historis `RESEARCH`

Aturan sumber snapshot:
- `source=AUTO`: pakai latest collected live snapshot jika tersedia, jika tidak fallback ke research dataset
- `source=LIVE`: pakai latest collected live snapshot
- `source=RESEARCH`: pakai snapshot historis dari dataset penelitian

Respons utama:
- `snapshot_time`
- `direction`
- `source`
- `provider`
- `live_snapshot_id`
- `summary.total_roads`
- `summary.mapped_roads`
- `summary.total_vehicle`
- `summary.mean_speed`
- `summary.status_counts`
- `summary.top_congestion`
- `rows[]` berisi `road_name`, `vehicle_total`, `vol_smp`, `avg_speed`, `congestion_score`, `status`, `latitude`, `longitude`
- pada mode live, `rows[]` juga dapat membawa `provider`, `provider_name`, `free_flow_speed`, `snapshot_provider`, `snapshot_id`, `fetched_at`

Catatan:
- `source=LIVE` tidak menerima parameter `at`
- jika frontend membutuhkan histori live, gunakan endpoint `/v1/live/history/*`

### `GET /v1/eda/compact`

Tujuan:
- menyediakan payload EDA ringkas yang selaras dengan tahap eksplorasi data pada metodologi penelitian
- memungkinkan frontend lain memakai data yang sama dengan tab `EDA` di dashboard Streamlit

Contoh:

```text
GET /v1/eda/compact
GET /v1/eda/compact?road_name=Antasari&direction=BOTH&target=vol_smp
GET /v1/eda/compact?road_name=Antasari&direction=OUTBOUND&target=vehicle_total&city_limit=120
```

Respons utama:
- `dataset`
- `quality_metrics`
- `citywide_trend`
- `correlation`
- `selected_series`
- `weekday_hour`
- `hourly_distribution`
- `descriptive_stats`
- `notes`

Payload ini dirancang untuk mendukung:
- ringkasan kualitas data
- tren agregat kota
- korelasi variabel inti `vehicle_total`, `vol_smp`, dan `avg_speed`
- pola jam-hari serta distribusi per jam pada ruas terpilih
- statistik deskriptif sebelum pemodelan ARIMA

Contoh klien siap pakai:

```text
GET /client/compact
GET /client/mobile
```

Kedua halaman contoh tersebut memakai endpoint compact dan dirancang untuk tetap ringan pada browser mobile.
Mode `FOCUS` pada keduanya mengunci viewport ke ruas terpilih dan menggambar koridor `Lancar`, `Padat`, serta `Macet`
mengikuti street centerline/polyline per ruas yang tersimpan pada cache geometry lokal.

### `GET /road/{road_name}/study/compact`

Tujuan:
- mengambil hasil studi ARIMA yang cukup untuk halaman detail
- membatasi payload holdout dan recent actuals

Contoh:

```text
GET /road/Antasari/study/compact
GET /road/Antasari/study/compact?direction=OUTBOUND&target=vol_smp&horizon=6&history_limit=12
```

Respons utama:
- `road_name`
- `direction`
- `target`
- `order`
- `train_size`
- `test_size`
- `metrics`
- `diagnostics`
- `latest_actual`
- `recent_actuals`
- `holdout_tail`
- `forecast`
- `forecast_summary`

### `GET /v1/exports/ranking/latest`

Tujuan:
- mengambil ranking performa model terbaru yang sudah diekspor untuk kebutuhan halaman Bab 4 atau leaderboard performa

Contoh:

```text
GET /v1/exports/ranking/latest?direction=BOTH&target=vol_smp
```

Catatan:
- endpoint ini membaca file export terbaru dari folder `exports/latest`
- generate dulu lewat `python -m utils.research_exports --direction BOTH --target vol_smp`

### `GET /v1/exports/ranking/generate`

Tujuan:
- menjalankan batch export performa model langsung dari web/client tanpa perlu memanggil CLI secara manual

Contoh:

```text
GET /v1/exports/ranking/generate?direction=BOTH&target=vol_smp
```

Respons utama:
- `generated_at`
- `direction`
- `target`
- `csv_path`
- `json_path`
- `top_csv_path`
- `summary_md_path`
- `rows`
- `valid_models`
- `error_count`

### `GET /v1/exports/ranking/latest/file`

Tujuan:
- mengunduh file hasil export batch terbaru dari folder `exports/latest`

Contoh:

```text
GET /v1/exports/ranking/latest/file?direction=BOTH&target=vol_smp&kind=csv
GET /v1/exports/ranking/latest/file?direction=BOTH&target=vol_smp&kind=top_csv
GET /v1/exports/ranking/latest/file?direction=BOTH&target=vol_smp&kind=summary_md
```

Catatan:
- `kind` mendukung `csv`, `json`, `top_csv`, dan `summary_md`
- endpoint ini cocok dipakai tombol download di frontend compact/mobile

### `GET /v1/live/overlay`

Tujuan:
- mengambil overlay kondisi live dari provider eksternal tanpa frontend perlu berbicara langsung ke API provider

Contoh:

```text
GET /v1/live/overlay?provider=HERE
GET /v1/live/overlay?provider=TOMTOM&include_incidents=true
```

Respons utama:
- `provider`
- `available`
- `error`
- `warnings`
- `fetched_at`
- `flow_items`
- `incident_items`
- `road_matches`
- `meta`

### `GET /v1/live/history/monitor`

Tujuan:
- menampilkan status scheduler koleksi live snapshot, ringkasan histori SQLite, recent snapshots, dan tail log collector

Contoh:

```text
GET /v1/live/history/monitor
GET /v1/live/history/monitor?provider=TOMTOM&hours=24&recent_limit=6&tail_lines=8
```

Respons utama:
- `checked_at`
- `task`
- `history_summary`
- `recent_snapshots`
- `log_path`
- `log_tail`

### `GET /road/{road_name}/series`

Endpoint ini sekarang menerima query `limit` agar frontend dapat menarik histori pendek terlebih dahulu.

Contoh:

```text
GET /road/Antasari/series?direction=BOTH&limit=24
```

## Kapan memakai endpoint penuh

Gunakan endpoint penuh hanya jika Anda memang membutuhkan seluruh tabel:
- `GET /snapshot`
- `GET /road/{road_name}/study`

Untuk dashboard operasional, frontend/mobile sebaiknya mulai dari endpoint ringkas lalu hanya memanggil endpoint penuh saat user membuka analisis detail.
