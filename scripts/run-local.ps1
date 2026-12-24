$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $projectRoot
if (-not (Test-Path '.venv\Scripts\python.exe')) {
    python -m venv .venv
}
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
& $python -m pip install -e '.[dev]'
& $python -m pytest
& $python -m opspilot.api
