# Ledger Lens engine: one-command setup and run for Windows (PowerShell).
#   .\run.ps1            set up (first time), run the engine, start the API on http://127.0.0.1:8000
#   .\run.ps1 engine     set up and run the engine once (writes docs\METRICS.md)
#   .\run.ps1 test       set up and run the tests
# The virtual environment goes in a short path ($env:LL_VENV, default $HOME\ledger-lens-venv) because
# scikit-learn's DLLs fail to load from very long folder paths on Windows.
param([string]$Task = "api")
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$venv = if ($env:LL_VENV) { $env:LL_VENV } else { Join-Path $HOME "ledger-lens-venv" }
$py = Join-Path $venv "Scripts\python.exe"

if (-not (Test-Path $py)) {
    Write-Host "Creating virtual environment in $venv ..."
    $launcher = Get-Command py -ErrorAction SilentlyContinue
    if ($launcher) { & py -3.11 -m venv $venv } else { & python -m venv $venv }
    if (-not (Test-Path $py)) { throw "Could not create a Python virtual environment. Install Python 3.11+ first." }
}
& $py -m pip install --disable-pip-version-check -q -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }

switch ($Task) {
    "test"   { & $py -m pytest -q -p no:warnings; exit $LASTEXITCODE }
    "engine" { & $py -m app.services.engine.pipeline --evaluate; exit $LASTEXITCODE }
    default {
        & $py -m app.services.engine.pipeline
        Write-Host "API on http://127.0.0.1:8000  (docs at /docs, Ctrl+C to stop)"
        & $py -m uvicorn app.main:app --host 127.0.0.1 --port 8000
    }
}
