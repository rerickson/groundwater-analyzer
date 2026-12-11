# Build the Windows desktop app and installer.
# Run from the repo root in PowerShell on Windows 10/11 x64 with Python 3.11-3.13 installed:
#   powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
# Optional code signing: set $env:SIGN_CERT_PATH (.pfx) and $env:SIGN_CERT_PASSWORD,
# or $env:SIGN_CERT_THUMBPRINT for a certificate in the Windows store / hardware token.
$ErrorActionPreference = "Stop"

# Pick a Python: $env:PYTHON, else the py launcher, else python on PATH (e.g. an activated conda env)
if ($env:PYTHON) { $py = $env:PYTHON }
elseif (Get-Command py -ErrorAction SilentlyContinue) { $py = "py -3" }
else { $py = "python" }
Write-Host "Using Python: $py"
Invoke-Expression "$py -m venv .venv-build"
.\.venv-build\Scripts\python -m pip install --upgrade pip
.\.venv-build\Scripts\python -m pip install -e ".[dev]"

# 1. Tests must pass before packaging (headless Qt)
$env:QT_QPA_PLATFORM = "offscreen"
.\.venv-build\Scripts\python -m pytest -q
Remove-Item Env:QT_QPA_PLATFORM

# 2. Freeze the app (one-folder build in dist\GroundFlowPro)
.\.venv-build\Scripts\pyinstaller packaging\groundflowpro.spec --noconfirm

# 3. Smoke-test the frozen exe headless
.\dist\GroundFlowPro\GroundFlowPro.exe run examples\Sample_Wells.xlsx -c examples\sample.gfp.json -o build\smoke
if ($LASTEXITCODE -ne 0) { throw "Frozen app smoke test failed" }

# 4. Sign the exe (skipped if no certificate configured)
function Sign($file) {
  if ($env:SIGN_CERT_THUMBPRINT) {
    signtool sign /sha1 $env:SIGN_CERT_THUMBPRINT /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 $file
  } elseif ($env:SIGN_CERT_PATH) {
    signtool sign /f $env:SIGN_CERT_PATH /p $env:SIGN_CERT_PASSWORD /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 $file
  } else { Write-Warning "No signing certificate configured: $file is UNSIGNED (SmartScreen will warn users)." }
}
Sign "dist\GroundFlowPro\GroundFlowPro.exe"

# 5. Build the per-user installer with Inno Setup 6 (https://jrsoftware.org/isinfo.php)
$iscc = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
          "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) {
  Write-Warning "Inno Setup 6 not found. Install it (winget install JRSoftware.InnoSetup) and re-run, or share dist\GroundFlowPro as a zip."
  Compress-Archive -Path dist\GroundFlowPro -DestinationPath dist\GroundFlowPro-portable-0.1.0.zip -Force
  Write-Host "Portable build: dist\GroundFlowPro-portable-0.1.0.zip"
  exit 0
}
& $iscc packaging\installer.iss
Sign "dist\installer\GroundFlowPro-Setup-0.1.0.exe"
Write-Host "Done: dist\installer\GroundFlowPro-Setup-0.1.0.exe"
