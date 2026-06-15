param(
    [string]$ProjectRoot = "",

    [string]$PythonExe = "",

    [string]$DataDir = "",

    [string]$DbPath = "",

    [string]$LogDir = "",

    [string]$Provider = "AUTO",

    [switch]$IncludeIncidents,

    [switch]$ForceRefresh
)

$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($ProjectRoot)) {
    $ProjectRoot = Split-Path -Parent $PSScriptRoot
}

if ([string]::IsNullOrWhiteSpace($PythonExe)) {
    $PythonExe = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
}

if ([string]::IsNullOrWhiteSpace($DataDir)) {
    $DataDir = Join-Path $ProjectRoot "data"
}

if ([string]::IsNullOrWhiteSpace($DbPath)) {
    $DbPath = Join-Path $DataDir "live_traffic_history.sqlite"
}

if ([string]::IsNullOrWhiteSpace($LogDir)) {
    $LogDir = Join-Path $ProjectRoot "logs"
}

if (-not (Test-Path $PythonExe)) {
    throw "Python environment tidak ditemukan: $PythonExe"
}

New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$script:LogPath = Join-Path $LogDir "live_snapshot_collection.log"

function Write-Log {
    param([string]$Message)

    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $line = "[$timestamp] $Message"
    Write-Output $line
    Add-Content -Path $script:LogPath -Value $line
}

$arguments = @(
    "-m",
    "utils.live_history",
    "--data-dir",
    $DataDir,
    "--db-path",
    $DbPath,
    "--provider",
    $Provider
)

if ($IncludeIncidents) {
    $arguments += "--include-incidents"
}

if ($ForceRefresh) {
    $arguments += "--force-refresh"
}

Push-Location $ProjectRoot
try {
    Write-Log "Memulai koleksi snapshot live."
    Write-Log "Provider : $Provider"
    Write-Log "Database : $DbPath"
    $output = & $PythonExe @arguments 2>&1
    $exitCode = $LASTEXITCODE

    foreach ($line in $output) {
        Write-Log ([string]$line)
    }

    if ($exitCode -ne 0) {
        throw "Collector live berhenti dengan exit code $exitCode."
    }

    Write-Log "Koleksi snapshot live selesai."
}
catch {
    Write-Log "Koleksi snapshot live gagal: $($_.Exception.Message)"
    throw
}
finally {
    Pop-Location
}
