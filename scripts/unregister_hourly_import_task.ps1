param(
    [string]$TaskName = "JakartaTrafficHourlyImport"
)

$ErrorActionPreference = "Stop"

& schtasks.exe /Query /TN $TaskName 1>$null 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Output "Scheduled task tidak ditemukan: $TaskName"
    exit 0
}

& schtasks.exe /Delete /TN $TaskName /F
if ($LASTEXITCODE -ne 0) {
    throw "Gagal menghapus scheduled task $TaskName."
}

Write-Output "Scheduled task dihapus: $TaskName"
