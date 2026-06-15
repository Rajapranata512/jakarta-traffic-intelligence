# Scheduler Windows untuk Impor dan Live Snapshot

Project ini menyediakan skrip PowerShell untuk dua otomasi terpisah:
- impor workbook historis per jam
- koleksi live snapshot berkala untuk real-time web mapping

## File

- `scripts/run_hourly_import.ps1`
- `scripts/register_hourly_import_task.ps1`
- `scripts/unregister_hourly_import_task.ps1`
- `scripts/run_live_snapshot_collection.ps1`
- `scripts/register_live_snapshot_task.ps1`
- `scripts/unregister_live_snapshot_task.ps1`
- `scripts/setup_live_snapshot_automation.ps1`
- `scripts/get_live_snapshot_monitor.ps1`

## Menjalankan impor sekali

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_hourly_import.ps1 `
  -WorkbookPath "C:\Users\ACER\Downloads\Permintaan Data - Traffic Counting 2025 (Hour) - Raja Adi Pranata BINUS (1).xlsx"
```

## Mendaftarkan scheduled task per jam

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\register_hourly_import_task.ps1 `
  -WorkbookPath "C:\Users\ACER\Downloads\Permintaan Data - Traffic Counting 2025 (Hour) - Raja Adi Pranata BINUS (1).xlsx"
```

Task yang dibuat:
- nama default: `JakartaTrafficHourlyImport`
- frekuensi: setiap 1 jam
- log: `logs/hourly_import.log`

## Menghapus scheduled task

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\unregister_hourly_import_task.ps1
```

## Menjalankan koleksi live snapshot sekali

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_live_snapshot_collection.ps1 `
  -Provider AUTO `
  -IncludeIncidents
```

## Mendaftarkan scheduled task live snapshot

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\register_live_snapshot_task.ps1 `
  -IntervalMinutes 5 `
  -Provider AUTO `
  -IncludeIncidents
```

Task yang dibuat:
- nama default: `JakartaTrafficLiveSnapshotCollection`
- frekuensi: setiap `IntervalMinutes`
- log: `logs/live_snapshot_collection.log`
- database: `data/live_traffic_history.sqlite`

## Setup otomatis live snapshot + monitor

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup_live_snapshot_automation.ps1 `
  -IntervalMinutes 5 `
  -Provider AUTO `
  -IncludeIncidents `
  -RunOnceAfterRegister
```

Script ini:
- mendaftarkan scheduled task live snapshot
- opsional menjalankan koleksi sekali setelah register
- langsung menampilkan payload monitor terbaru

## Monitoring scheduler live snapshot

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\get_live_snapshot_monitor.ps1
```

Output monitor memuat:
- status scheduled task
- waktu run terakhir dan run berikutnya
- ringkasan snapshot historis dari SQLite
- recent snapshots
- tail log collector

## Menjalankan hybrid stack sambil memastikan scheduler live aktif

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start_hybrid_stack.ps1 `
  -EnableLiveScheduler `
  -LiveSchedulerIntervalMinutes 5 `
  -LiveSchedulerProvider AUTO `
  -LiveIncludeIncidents
```

## Dampak pada penelitian

Dengan scheduler ini, komponen dataset historis menjadi lebih kuat untuk diklaim sebagai:
- `pembaruan data penelitian per jam`

Untuk kebutuhan `real-time web mapping`, gunakan scheduler koleksi live snapshot berkala. Klaim `real-time penuh` tetap tidak tepat jika sumber data belum berasal dari stream sensor kontinu tanpa jeda.
