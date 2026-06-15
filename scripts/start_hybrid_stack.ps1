param(
    [string]$ApiHost = "127.0.0.1",
    [int]$ApiPort = 8000,
    [int]$DashboardPort = 8501,
    [switch]$EnableLiveScheduler,
    [int]$LiveSchedulerIntervalMinutes = 5,
    [string]$LiveSchedulerProvider = "AUTO",
    [switch]$LiveIncludeIncidents,
    [switch]$LiveForceRefresh
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if ($EnableLiveScheduler) {
    $setupScript = Join-Path $root "scripts\setup_live_snapshot_automation.ps1"
    $setupParams = @{
        ProjectRoot = $root
        IntervalMinutes = $LiveSchedulerIntervalMinutes
        Provider = $LiveSchedulerProvider
    }
    if ($LiveIncludeIncidents) {
        $setupParams["IncludeIncidents"] = $true
    }
    if ($LiveForceRefresh) {
        $setupParams["ForceRefresh"] = $true
    }
    & $setupScript @setupParams
}

Start-Process -FilePath "powershell.exe" -ArgumentList "-ExecutionPolicy", "Bypass", "-NoExit", "-File", ".\\scripts\\start_api.ps1", "-HostAddress", $ApiHost, "-Port", $ApiPort

& ".\.venv\Scripts\python.exe" -m streamlit run app.py --server.port $DashboardPort
