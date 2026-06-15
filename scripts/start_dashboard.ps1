param(
    [int]$Port = 8501
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

& ".\.venv\Scripts\python.exe" -m streamlit run app.py --server.port $Port
