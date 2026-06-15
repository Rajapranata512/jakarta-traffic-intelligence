# Live Hybrid Setup

Mode hybrid berarti:
- dataset skripsi lokal tetap menjadi sumber analisis utama
- overlay live di peta diambil dari provider eksternal jika API key tersedia

## Provider yang didukung

- `HERE`
- `TOMTOM`

## Setup cepat dengan `.env`

Salin `.env.example` menjadi `.env`, lalu isi key Anda:

```env
LIVE_TRAFFIC_PROVIDER=TOMTOM
TOMTOM_API_KEY=replace_with_your_tomtom_key
```

`app.py` dan `api.py` sekarang akan membaca `.env` otomatis saat start.

## Environment variables

Gunakan PowerShell untuk sesi saat ini:

```powershell
$env:LIVE_TRAFFIC_PROVIDER="HERE"
$env:HERE_API_KEY="your_here_api_key"
$env:LIVE_TRAFFIC_TIMEOUT_SECONDS="15"
$env:LIVE_TRAFFIC_CACHE_TTL_SECONDS="300"
```

Atau untuk TomTom:

```powershell
$env:LIVE_TRAFFIC_PROVIDER="TOMTOM"
$env:TOMTOM_API_KEY="your_tomtom_api_key"
$env:TOMTOM_LIVE_MAX_POINTS="51"
```

## Menjalankan aplikasi

Dengan script PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start_api.ps1
powershell -ExecutionPolicy Bypass -File .\scripts\start_dashboard.ps1
```

Atau jalankan stack sekaligus:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start_hybrid_stack.ps1
```

Atau manual:

Dashboard:

```powershell
python -m streamlit run app.py
```

API:

```powershell
uvicorn api:app --host 127.0.0.1 --port 8000
```

Client compact:

```text
http://127.0.0.1:8000/client/compact
```

## Endpoint live

- `GET /live/providers`
- `GET /live/overlay?provider=HERE`
- `GET /v1/live/providers`
- `GET /v1/live/overlay?provider=TOMTOM`

## Catatan implementasi

- `HERE` memakai query area kota berbasis `bbox`
- `TOMTOM` memakai query flow berbasis titik koordinat ruas dataset, lalu digabung dengan incident area
- kedua provider hanya menambah lapisan live, bukan menggantikan dataset penelitian

## Posisi akademik

Untuk skripsi, mode hybrid ini memungkinkan Anda menyatakan:
- forecasting dan evaluasi model dilakukan pada dataset penelitian yang terkontrol
- kondisi live pada peta dipakai sebagai real-time web mapping berbasis update periodik

Itu selaras dengan tujuan penelitian `Real-Time Traffic Congestion Web Mapping Using Statistical Time-Series Regression Model`: peta kota menampilkan kondisi live terbaru, sedangkan ARIMA tetap dipakai sebagai model statistik deret waktu untuk prediksi lalu lintas.
