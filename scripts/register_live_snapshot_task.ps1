param(
    [string]$TaskName = "JakartaTrafficLiveSnapshotCollection",

    [int]$IntervalMinutes = 5,

    [string]$ProjectRoot = "",

    [string]$PythonExe = "",

    [string]$LogDir = "",

    [string]$Provider = "AUTO",

    [switch]$IncludeIncidents,

    [switch]$ForceRefresh
)

$ErrorActionPreference = "Stop"

if ($IntervalMinutes -lt 1) {
    throw "IntervalMinutes minimal 1."
}

function Escape-PowerShellSingleQuotedValue {
    param([string]$Value)

    return $Value.Replace("'", "''")
}

if ([string]::IsNullOrWhiteSpace($ProjectRoot)) {
    $ProjectRoot = Split-Path -Parent $PSScriptRoot
}

if ([string]::IsNullOrWhiteSpace($PythonExe)) {
    $PythonExe = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
}

if ([string]::IsNullOrWhiteSpace($LogDir)) {
    $LogDir = Join-Path $ProjectRoot "logs"
}

$runnerPath = Join-Path $ProjectRoot "scripts\run_live_snapshot_collection.ps1"
if (-not (Test-Path $runnerPath)) {
    throw "Runner script tidak ditemukan: $runnerPath"
}

$launcherPath = Join-Path $ProjectRoot "task_live_snapshot.ps1"
$launcherCommandParts = @(
    "& '" + (Escape-PowerShellSingleQuotedValue $runnerPath) + "'",
    "-Provider '" + (Escape-PowerShellSingleQuotedValue $Provider) + "'"
)

if ($IncludeIncidents) {
    $launcherCommandParts += "-IncludeIncidents"
}

if ($ForceRefresh) {
    $launcherCommandParts += "-ForceRefresh"
}

$launcherContent = @(
    '$ErrorActionPreference = "Stop"',
    ("Set-Location -LiteralPath '{0}'" -f (Escape-PowerShellSingleQuotedValue $ProjectRoot)),
    ($launcherCommandParts -join " ")
)
Set-Content -Path $launcherPath -Value $launcherContent -Encoding Ascii

$startAt = (Get-Date).AddMinutes(1)
$powerShellExe = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
$actionArgs = '-NoProfile -ExecutionPolicy Bypass -File "' + $launcherPath + '"'
$action = New-ScheduledTaskAction -Execute $powerShellExe -Argument $actionArgs
$trigger = New-ScheduledTaskTrigger -Once -At $startAt `
    -RepetitionInterval (New-TimeSpan -Minutes $IntervalMinutes) `
    -RepetitionDuration (New-TimeSpan -Days 3650)
$principal = New-ScheduledTaskPrincipal `
    -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) `
    -LogonType Interactive `
    -RunLevel Limited

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $action `
    -Trigger $trigger `
    -Principal $principal `
    -Description "Collect live traffic snapshots for the Jakarta traffic research dashboard." `
    -Force | Out-Null

Write-Output "Scheduled task live snapshot berhasil dibuat."
Write-Output "Task name : $TaskName"
Write-Output "Interval  : $IntervalMinutes menit"
Write-Output "Mulai jam : $($startAt.ToString("HH:mm"))"
Write-Output "Runner    : $runnerPath"
Write-Output "Launcher  : $launcherPath"
Write-Output "Provider  : $Provider"
