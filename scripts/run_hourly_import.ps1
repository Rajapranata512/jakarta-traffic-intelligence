param(
    [Parameter(Mandatory = $true)]
    [string]$WorkbookPath,

    [string]$ProjectRoot = "",

    [string]$PythonExe = "",

    [string]$DataDir = "",

    [string]$LogDir = "",

    [switch]$ExportRoadCsv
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

if ([string]::IsNullOrWhiteSpace($LogDir)) {
    $LogDir = Join-Path $ProjectRoot "logs"
}

if (-not (Test-Path $WorkbookPath)) {
    throw "Workbook tidak ditemukan: $WorkbookPath"
}

if (-not (Test-Path $PythonExe)) {
    throw "Python environment tidak ditemukan: $PythonExe"
}

New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$script:LogPath = Join-Path $LogDir "hourly_import.log"

function Write-Log {
    param([string]$Message)

    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $line = "[$timestamp] $Message"
    Write-Output $line
    Add-Content -Path $script:LogPath -Value $line
}

$arguments = @(
    "-m",
    "utils.workbook_importer",
    "--source",
    $WorkbookPath,
    "--data-dir",
    $DataDir
)

if ($ExportRoadCsv) {
    $arguments += "--export-road-csv"
}

Push-Location $ProjectRoot
try {
    Write-Log "Memulai impor workbook."
    Write-Log "Workbook: $WorkbookPath"
    $output = & $PythonExe @arguments 2>&1
    $exitCode = $LASTEXITCODE

    foreach ($line in $output) {
        Write-Log ([string]$line)
    }

    if ($exitCode -ne 0) {
        throw "Importer berhenti dengan exit code $exitCode."
    }

    Write-Log "Impor selesai."
}
catch {
    Write-Log "Impor gagal: $($_.Exception.Message)"
    throw
}
finally {
    Pop-Location
}
