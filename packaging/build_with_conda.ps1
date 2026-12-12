# One-click Windows build using Miniconda/Anaconda. Run via Build-Installer.bat in the repo root.
# Steps: private conda env -> install -> tests -> PyInstaller -> smoke test -> MSI (WiX Toolset 5.0.2).
# The console only shows step progress; all tool output goes to build_log.txt in the repo root.
$ErrorActionPreference = "Continue"   # native tools write progress to stderr; failures are checked via exit codes
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$log = Join-Path $root "build_log.txt"
"GroundFlow Pro build - $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" | Out-File $log -Encoding utf8
$WixVersion = "5.0.2"   # pinned: WiX v6+ requires a paid maintenance fee for revenue-generating use
$AppVersion = ((Select-String -Path pyproject.toml -Pattern '^version\s*=\s*"([^"]+)"').Matches[0].Groups[1].Value)
$timer = [Diagnostics.Stopwatch]::StartNew()
$env:DOTNET_CLI_TELEMETRY_OPTOUT = "1"; $env:DOTNET_NOLOGO = "1"   # quiet .NET first-run banner, no telemetry

function Log($t) { $t | Out-File $log -Append -Encoding utf8 }
function Step($n, $t) {
  Write-Host ("  [{0}/6] {1,-38}" -f $n, $t) -NoNewline
  Log ""; Log "==== [$n/6] $t ===="
  $script:stepTimer = [Diagnostics.Stopwatch]::StartNew()
}
function Done($extra = "") {
  Write-Host ("done ({0:N0}s) {1}" -f $script:stepTimer.Elapsed.TotalSeconds, $extra) -ForegroundColor Green
}
# Run a native command with all output sent to the log; throw with a short message on failure.
function Run([string]$what, [scriptblock]$cmd) {
  Log "> $what"
  & $cmd 2>&1 | ForEach-Object { "$_" } | Out-File $log -Append -Encoding utf8
  if ($LASTEXITCODE -ne 0) { throw "$what failed (exit code $LASTEXITCODE)" }
}

Write-Host ""
Write-Host "  Building GroundFlow Pro $AppVersion installer" -ForegroundColor Cyan
Write-Host "  (first run takes 5-10 minutes; details go to build_log.txt)"
Write-Host ""
$ok = $false
try {
  Step 1 "Locating conda"
  # $env:CONDA is set on GitHub Actions Windows runners (C:\Miniconda)
  $conda = @("$env:CONDA\Scripts\conda.exe",
             "$env:USERPROFILE\miniconda3\Scripts\conda.exe", "$env:USERPROFILE\anaconda3\Scripts\conda.exe",
             "$env:USERPROFILE\miniforge3\Scripts\conda.exe", "$env:ProgramData\miniforge3\Scripts\conda.exe",
             "$env:ProgramData\miniconda3\Scripts\conda.exe", "$env:ProgramData\anaconda3\Scripts\conda.exe") |
           Where-Object { Test-Path $_ } | Select-Object -First 1
  if (-not $conda) { throw "conda.exe not found. Install Miniconda (https://docs.conda.io) and run again." }
  Log "conda: $conda"; Done

  Step 2 "Preparing Python environment"
  $envdir = Join-Path $root ".conda-build"
  if (-not (Test-Path "$envdir\python.exe")) { Run "conda create" { & $conda create -p $envdir -c conda-forge --override-channels python=3.12 -y } }
  $py = "$envdir\python.exe"
  # Equivalent of `conda activate`: conda keeps Python's DLLs (ffi, libexpat, OpenSSL, ...) in
  # Library\bin. Without this, PyInstaller cannot find them and the frozen app fails to start.
  $env:CONDA_PREFIX = $envdir
  $env:PATH = "$envdir;$envdir\Library\mingw-w64\bin;$envdir\Library\usr\bin;$envdir\Library\bin;$envdir\Scripts;$envdir\bin;$env:PATH"
  Run "pip upgrade" { & $py -m pip install --upgrade pip --quiet --no-warn-script-location }
  Run "pip install" { & $py -m pip install -e ".[dev]" --quiet --no-warn-script-location }
  Done

  Step 3 "Running tests"
  $env:QT_QPA_PLATFORM = "offscreen"
  Run "pytest" { & $py -m pytest -v -p no:cacheprovider }
  Remove-Item Env:QT_QPA_PLATFORM
  $passed = (Select-String -Path $log -Pattern '(\d+) passed' | Select-Object -Last 1).Matches[0].Groups[1].Value
  Done "- $passed passed"

  Step 4 "Packaging application"
  Run "PyInstaller" { & $py -m PyInstaller packaging\groundflowpro.spec --noconfirm --log-level WARN }
  $bundled = Get-ChildItem dist\GroundFlowPro -Recurse -Filter *.dll | ForEach-Object { $_.Name.ToLower() }
  $missing = @("ffi", "libexpat", "libcrypto", "libssl") |
             Where-Object { $p = $_; -not ($bundled | Where-Object { $_.StartsWith($p) }) }
  if ($missing) { throw "Packaged app is missing DLLs: $($missing -join ', ')" }
  Done

  Step 5 "Checking packaged app"
  Remove-Item build\smoke -Recurse -Force -ErrorAction SilentlyContinue
  $p = Start-Process -FilePath "dist\GroundFlowPro\GroundFlowPro.exe" -Wait -PassThru -WindowStyle Hidden `
         -ArgumentList @("run", "examples\Sample_Wells.xlsx", "-c", "examples\sample.gfp.json", "-o", "build\smoke")
  Log "smoke test exit code: $($p.ExitCode)"
  if (-not (Test-Path "build\smoke\Sample_Wells_report.pdf")) { throw "Packaged app did not produce the example report" }
  Done

  Step 6 "Building MSI installer"
  $wix = "$env:USERPROFILE\.dotnet\tools\wix.exe"
  $haveWix = (Test-Path $wix) -and ((& $wix --version 2>$null) -like "$WixVersion*")
  if (-not $haveWix) {
    # The .NET *runtime* alone (installed by many apps) can't install tools; the SDK is needed.
    $hasSdk = $false
    if (Get-Command dotnet -ErrorAction SilentlyContinue) { $hasSdk = [bool]((& dotnet --list-sdks 2>$null) -match '^\d') }
    Log "dotnet SDK present: $hasSdk"
    if (-not $hasSdk) {
      if ($env:CI) { throw "MSI step needs the .NET SDK, which is not installed on this runner" }
      Write-Host ""
      $ans = Read-Host "        The MSI builder needs the free .NET 8 SDK (one-time, ~200 MB). Install it now? [Y/N]"
      if ($ans -notmatch '^[Yy]') { throw "MSI step skipped: .NET SDK not installed" }
      Write-Host ("  [6/6] {0,-38}" -f "Installing .NET SDK + WiX") -NoNewline
      Run "winget .NET SDK" { winget install --id Microsoft.DotNet.SDK.8 -e --silent --accept-source-agreements --accept-package-agreements }
      $env:PATH = "$env:ProgramFiles\dotnet;$env:PATH"
      if (-not ((& "$env:ProgramFiles\dotnet\dotnet.exe" --list-sdks 2>$null) -match '^\d')) {
        throw ".NET SDK install did not complete. Close this window and run Build-Installer.bat again."
      }
    }
    if (Test-Path $wix) { Run "wix uninstall" { dotnet tool uninstall --global wix } }
    Run "wix install" { dotnet tool install --global wix --version $WixVersion }
  }
  $exts = (& $wix extension list -g 2>$null) -join "`n"
  foreach ($e in "WixToolset.UI.wixext", "WixToolset.Util.wixext") {
    if ($exts -notmatch [regex]::Escape("$e $WixVersion")) { Run "wix extension $e" { & $wix extension add -g "$e/$WixVersion" } }
  }
  New-Item -ItemType Directory -Force dist\installer | Out-Null
  $msi = Join-Path $root "dist\installer\GroundFlowPro-$AppVersion-x64.msi"
  Push-Location packaging\msi
  try {
    Run "wix build" { & $wix build Package.wxs -arch x64 -ext WixToolset.UI.wixext -ext WixToolset.Util.wixext `
                        -d "Version=$AppVersion" -d "SourceDir=$root\dist\GroundFlowPro" -o $msi }
  } finally { Pop-Location }
  Done ("- {0:N0} MB" -f ((Get-Item $msi).Length / 1MB))
  $ok = $true
}
catch {
  Write-Host "failed" -ForegroundColor Red
  Log "ERROR: $_"
  Write-Host ""
  Write-Host "  BUILD FAILED: $_" -ForegroundColor Red
  Write-Host "  Details: $log"
}
if ($ok) {
  Write-Host ""
  Write-Host ("  BUILD SUCCEEDED in {0:N0} min" -f $timer.Elapsed.TotalMinutes) -ForegroundColor Green
  Write-Host "  Installer: $msi"
  Write-Host "  Share that one .msi file; users double-click it to install (no admin rights needed)."
  if (-not $env:CI) { Start-Process explorer.exe "/select,`"$msi`"" }
}
Write-Host ""
if ($env:CI) {   # unattended (GitHub Actions): no prompt, report failure through the exit code
  if ($ok) { exit 0 } else { exit 1 }
}
Read-Host "  Press Enter to close" | Out-Null
