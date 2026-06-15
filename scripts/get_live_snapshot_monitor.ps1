param(
    [string]$TaskName = "JakartaTrafficLiveSnapshotCollection",

    [string]$ProjectRoot = "",

    [string]$PythonExe = "",

    [string]$DbPath = "",

    [string]$LogPath = "",

    [string]$Provider = "ALL",

    [int]$Hours = 24,

    [int]$RecentLimit = 8,

    [int]$TailLines = 12
)

$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($ProjectRoot)) {
    $ProjectRoot = Split-Path -Parent $PSScriptRoot
}

if ([string]::IsNullOrWhiteSpace($PythonExe)) {
    $PythonExe = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
}

if ([string]::IsNullOrWhiteSpace($DbPath)) {
    $DbPath = Join-Path $ProjectRoot "data\live_traffic_history.sqlite"
}

if ([string]::IsNullOrWhiteSpace($LogPath)) {
    $LogPath = Join-Path $ProjectRoot "logs\live_snapshot_collection.log"
}

if (-not (Test-Path $PythonExe)) {
    throw "Python environment tidak ditemukan: $PythonExe"
}

$arguments = @(
    "-m",
    "utils.live_monitor",
    "--db-path",
    $DbPath,
    "--provider",
    $Provider,
    "--hours",
    $Hours,
    "--recent-limit",
    $RecentLimit,
    "--tail-lines",
    $TailLines,
    "--log-path",
    $LogPath,
    "--task-name",
    $TaskName
)

Push-Location $ProjectRoot
try {
    & $PythonExe @arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Monitor scheduler live berhenti dengan exit code $LASTEXITCODE."
    }
}
finally {
    Pop-Location
}
