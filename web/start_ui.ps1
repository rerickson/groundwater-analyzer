# Starts the GroundFlow Pro web UI (Vite dev server, http://localhost:5173).
$ErrorActionPreference = "Continue"
Set-Location (Join-Path $PSScriptRoot "ui")
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
  Write-Host "Node.js (npm) is not installed or not on PATH." -ForegroundColor Red
  Write-Host "Install Node.js LTS from https://nodejs.org or run:  winget install OpenJS.NodeJS.LTS" -ForegroundColor Yellow
  Write-Host "Then close and re-open this window." -ForegroundColor Yellow
  Read-Host "Press Enter to close"; exit 1
}
if (-not (Test-Path "node_modules")) {
  Write-Host "Installing web UI packages (first run only)..." -ForegroundColor Cyan
  npm install --no-fund --no-audit
  if ($LASTEXITCODE -ne 0) { Write-Host "npm install failed" -ForegroundColor Red; Read-Host "Press Enter"; exit 1 }
}
Write-Host "GroundFlow Pro web UI: http://localhost:5173  (needs the API server running)" -ForegroundColor Green
npm run dev -- --open
