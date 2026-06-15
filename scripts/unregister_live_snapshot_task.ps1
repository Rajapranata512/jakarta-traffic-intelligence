param(
    [string]$TaskName = "JakartaTrafficLiveSnapshotCollection"
)

$ErrorActionPreference = "Stop"

$queryArgs = @("/Query", "/TN", $TaskName)
& schtasks.exe @queryArgs *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Output "Scheduled task tidak ditemukan: $TaskName"
    exit 0
}

$deleteArgs = @("/Delete", "/TN", $TaskName, "/F")
& schtasks.exe @deleteArgs
if ($LASTEXITCODE -ne 0) {
    throw "Gagal menghapus scheduled task $TaskName."
}

Write-Output "Scheduled task live snapshot dihapus: $TaskName"
