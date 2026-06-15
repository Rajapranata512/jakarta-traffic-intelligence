param(
    [string]$HostAddress = "127.0.0.1",
    [int]$Port = 8000
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

& ".\.venv\Scripts\python.exe" -m uvicorn api:app --host $HostAddress --port $Port
