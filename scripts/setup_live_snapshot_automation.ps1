param(
    [string]$TaskName = "JakartaTrafficLiveSnapshotCollection",

    [int]$IntervalMinutes = 5,

    [string]$ProjectRoot = "",

    [string]$PythonExe = "",

    [string]$LogDir = "",

    [string]$Provider = "AUTO",

    [switch]$IncludeIncidents,

    [switch]$ForceRefresh,

    [switch]$RunOnceAfterRegister
)

$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($ProjectRoot)) {
    $ProjectRoot = Split-Path -Parent $PSScriptRoot
}

$registerScript = Join-Path $ProjectRoot "scripts\register_live_snapshot_task.ps1"
$runnerScript = Join-Path $ProjectRoot "scripts\run_live_snapshot_collection.ps1"
$monitorScript = Join-Path $ProjectRoot "scripts\get_live_snapshot_monitor.ps1"

if (-not (Test-Path $registerScript)) {
    throw "Register script tidak ditemukan: $registerScript"
}

if (-not (Test-Path $runnerScript)) {
    throw "Runner script tidak ditemukan: $runnerScript"
}

if (-not (Test-Path $monitorScript)) {
    throw "Monitor script tidak ditemukan: $monitorScript"
}

$registerParams = @{
    TaskName = $TaskName
    IntervalMinutes = $IntervalMinutes
    ProjectRoot = $ProjectRoot
    Provider = $Provider
}

if (-not [string]::IsNullOrWhiteSpace($PythonExe)) {
    $registerParams["PythonExe"] = $PythonExe
}

if (-not [string]::IsNullOrWhiteSpace($LogDir)) {
    $registerParams["LogDir"] = $LogDir
}

if ($IncludeIncidents) {
    $registerParams["IncludeIncidents"] = $true
}

if ($ForceRefresh) {
    $registerParams["ForceRefresh"] = $true
}

& $registerScript @registerParams

if ($RunOnceAfterRegister) {
    $runParams = @{
        ProjectRoot = $ProjectRoot
        Provider = $Provider
    }
    if (-not [string]::IsNullOrWhiteSpace($PythonExe)) {
        $runParams["PythonExe"] = $PythonExe
    }
    if ($IncludeIncidents) {
        $runParams["IncludeIncidents"] = $true
    }
    if ($ForceRefresh) {
        $runParams["ForceRefresh"] = $true
    }
    & $runnerScript @runParams
}

& $monitorScript -TaskName $TaskName -ProjectRoot $ProjectRoot -Provider $Provider
