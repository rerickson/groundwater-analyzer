# Starts the GroundFlow Pro local API server (http://127.0.0.1:8000, docs at /docs).
# Uses the repo's .conda-build environment (created by Build-Installer.bat), or creates it.
$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$envdir = Join-Path $root ".conda-build"
if (-not (Test-Path "$envdir\python.exe")) {
  $conda = @("$env:USERPROFILE\miniconda3\Scripts\conda.exe", "$env:USERPROFILE\anaconda3\Scripts\conda.exe",
             "$env:ProgramData\miniconda3\Scripts\conda.exe", "$env:ProgramData\anaconda3\Scripts\conda.exe") |
           Where-Object { Test-Path $_ } | Select-Object -First 1
  if (-not $conda) { Write-Host "conda not found. Install Miniconda first." -ForegroundColor Red; Read-Host "Press Enter"; exit 1 }
  Write-Host "Creating Python environment (.conda-build)..." -ForegroundColor Cyan
  & $conda create -p $envdir -c conda-forge --override-channels python=3.12 -y | Out-Host
}
$env:CONDA_PREFIX = $envdir
$env:PATH = "$envdir;$envdir\Library\mingw-w64\bin;$envdir\Library\usr\bin;$envdir\Library\bin;$envdir\Scripts;$envdir\bin;$env:PATH"
$py = "$envdir\python.exe"
Write-Host "Installing/updating server packages (first run takes a few minutes)..." -ForegroundColor Cyan
& $py -m pip install -e ".[web]" --quiet --no-warn-script-location 2>&1 | Out-Host
if ($LASTEXITCODE -ne 0) { Write-Host "pip install failed" -ForegroundColor Red; Read-Host "Press Enter"; exit 1 }
Write-Host ""
Write-Host "GroundFlow Pro API: http://127.0.0.1:8000   (API docs: http://127.0.0.1:8000/docs)" -ForegroundColor Green
Write-Host "Leave this window open while using the web app. Press Ctrl+C to stop." -ForegroundColor Green
& $py -m groundflow_server --host 127.0.0.1 --port 8000
