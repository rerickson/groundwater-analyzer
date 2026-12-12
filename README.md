# GroundFlow Pro — free groundwater modeling from a well spreadsheet

[![CI](https://github.com/rerickson/groundwater-analyzer/actions/workflows/ci.yml/badge.svg)](https://github.com/rerickson/groundwater-analyzer/actions/workflows/ci.yml)
[![Latest release](https://img.shields.io/github/v/release/rerickson/groundwater-analyzer?include_prereleases)](https://github.com/rerickson/groundwater-analyzer/releases/latest)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)

**GroundFlow Pro** is a free, open-source Windows desktop app (with a Python library, CLI and local web version) that turns an Excel workbook of well data into hydrogeologic deliverables: **hydrogeologic cross sections**, a **kriged water-table contour map**, a **calibrated MODFLOW-compatible groundwater flow model**, **sensitivity analysis**, and **MODFLOW 6 input files**, in minutes instead of days.

**[⬇ Download the Windows installer](https://github.com/rerickson/groundwater-analyzer/releases/latest)** · [Website](https://rerickson.github.io/groundwater-analyzer/) · [Input template](docs/INPUT_TEMPLATE.md) · [Ask a question or report a problem](https://github.com/rerickson/groundwater-analyzer/issues/new/choose)

### Who it's for
- **Hydrogeologists and small consultancies** who need screening-level figures and a first-pass model without a full modeling suite: a free alternative to GMS, Groundwater Vistas or Surfer + Strater for routine work.
- **Water districts and small utilities** answering wellhead-protection, drawdown and water-supply questions.
- **Teachers and students** learning kriging, finite-difference groundwater flow, calibration and sensitivity with transparent, scriptable code.

### What it does
- **Data checks**: duplicate locations, reversed screen intervals, non-numeric water levels, mixed measurement dates, K outliers, and wells to review against the regional trend
- **Cross sections** at a fixed vertical exaggeration (≤10×), in stacked panels at one scale
- **Water-table contours** using universal kriging with leave-one-out cross-validation and outlier flags
- **2D steady-state flow model**: a MODFLOW-compatible finite-difference solver, calibrated toward measured K values, with a water budget
- **Sensitivity analysis**: tornado chart, composite scaled sensitivity, and a check for K vs recharge trade-off
- **Export**: PDF report, PNG figures, `results.json` and MODFLOW 6 input files

`examples/` holds an anonymized sample dataset (35 wells, 2 cross-section lines, one river) and its project file. Well IDs, owners and place names are replaced and coordinates are shifted, so it does not describe a real location.

> Screening-level tool. Results depend on the stated assumptions and must be reviewed by a qualified hydrogeologist. The software is provided "as is", without warranty of any kind (see [LICENSE](LICENSE)).

| Cross sections | Water table |
|---|---|
| ![Cross sections](docs/screenshots/cross_sections_tab.png) | ![Water table](docs/screenshots/water_table_tab.png) |
| **Flow model** | **Sensitivity** |
| ![Flow model](docs/screenshots/flow_model_tab.png) | ![Sensitivity](docs/screenshots/sensitivity_tab.png) |

## Install

**Windows:** download `GroundFlowPro-<version>-x64.msi` from the [latest release](https://github.com/rerickson/groundwater-analyzer/releases/latest) and double-click it. No admin rights needed. The installer isn't code-signed yet, so Windows SmartScreen may ask you to click *More info ▸ Run anyway* the first time.

**macOS, Linux and Python users:** install from source (below). The core library, CLI, desktop app and web version run anywhere Python 3.10+ and Qt run.

## Questions or problems?
**Please [open an issue](https://github.com/rerickson/groundwater-analyzer/issues/new/choose)**, whether it's a question about using the tool, a result that looks wrong, a workbook that won't load, or an idea for a feature. Questions are welcome; no issue is too small. If you attach data, remove or anonymize owner names and exact well locations first, because issues are public.

## Quick start (from source)

```bash
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[app]"
groundflow                                          # start the desktop app
groundflow gui examples/sample.gfp.json             # open the example project
groundflow run examples/Sample_Wells.xlsx -c examples/sample.gfp.json -o out   # headless
groundflow check examples/Sample_Wells.xlsx         # data checks only
```

In the app: **File ▸ Open Workbook** (or Open Project) → adjust **Settings** → **Run ▸ Run All (F5)** → **File ▸ Export Results**.

## Web version (local preview)
`web/` has a React + TypeScript + Vite UI and a FastAPI server, both on the same `groundflow` core. On Windows, double-click **`web\Start-Web.bat`**. See [web/README.md](web/README.md).

## Install profiles
| Extra | Use |
|---|---|
| *(none)* | Core library only, e.g. on a web server: numpy, scipy, openpyxl, pykrige |
| `[viz]` | + matplotlib figures and PDF report |
| `[mf6]` | + flopy for MODFLOW 6 export |
| `[app]` | Everything + PySide6 desktop UI |
| `[web]` | + FastAPI/uvicorn local API server for the web UI |
| `[dev]` | + pytest, pytest-qt, PyInstaller |

## Tests
```bash
pip install -e ".[dev]"
QT_QPA_PLATFORM=offscreen pytest -q      # 36 tests incl. headless GUI test
```

## Building the Windows installer
On a Windows 10/11 x64 machine with Miniconda or Miniforge installed, double-click **`Build-Installer.bat`**. The console shows six progress lines; all tool output goes to `build_log.txt`.

The build creates a private conda environment from the conda-forge channel, runs the tests, freezes the app with PyInstaller (`packaging/groundflowpro.spec`), smoke-tests the frozen exe on the sample example, and builds **`dist\installer\GroundFlowPro-<version>-x64.msi`** with WiX Toolset 5.0.2 (`packaging/msi/Package.wxs`). On the first run it installs WiX as a .NET global tool, and asks before installing the .NET 8 SDK if that is missing.

The MSI is a standard Windows installer:
- A per-user install by default, into `%LOCALAPPDATA%\Programs\GroundFlow Pro`, so no admin prompt.
- Start-menu shortcuts (the app and the example project) and a desktop shortcut.
- An entry in Add/Remove Programs with the app icon.
- A "Launch GroundFlow Pro" checkbox on the last page.
- New versions replace old ones automatically (fixed `UpgradeCode`; bump `version` in `pyproject.toml`).
- IT can deploy silently per machine: `msiexec /i GroundFlowPro-0.1.0-x64.msi ALLUSERS=1 /qn`. Add `DESKTOPSHORTCUT=0` to skip the desktop icon.

WiX is pinned to v5 so the build has no licensing strings attached (WiX v6+ asks revenue-generating users to pay the Open Source Maintenance Fee). `packaging/installer.iss` (Inno Setup) is kept as an alternative `.exe` installer. The installer's licence page (`packaging/msi/license.rtf`) is generated from `LICENSE` with `python packaging/msi/tools/license2rtf.py LICENSE packaging/msi/license.rtf`. Release builds are not yet code-signed, so Windows SmartScreen may warn on first run.

To refresh the screenshots in `docs/screenshots/`, run `python packaging/make_screenshots.py`.

PyInstaller cannot cross-compile, so the Windows `.exe` has to be built on Windows. The same spec built on Linux produces a working 406 MB app folder (about 160 MB compressed). Most of that is Qt, SciPy and NumPy.

## Layout
```
src/groundflow/        core library (no UI) — see docs/ARCHITECTURE.md
src/groundflow_viz/    matplotlib figures + report export
src/groundflow_app/    PySide6 desktop app + CLI
src/groundflow_server/ FastAPI web API (HTTP layer over the core)
web/                   React + TypeScript + Vite UI and Windows launchers
tests/                 pytest suite
packaging/             PyInstaller spec, Windows build script, WiX MSI (msi/), Inno Setup alternative
examples/              anonymized sample workbook + project file
docs/                  ARCHITECTURE.md, INPUT_TEMPLATE.md, screenshots, social-preview.png
site/                  project website (GitHub Pages)
```

## Known limitations (POC)
- Rivers, model bounds and K zones beyond a single split are set in the project file, not yet in the UI.
- One layer, confined-equivalent; saturated thickness is a user assumption.
- MODFLOW 6 files are exported but not run in-app (bundling and running `mf6.exe` is the next step).
- Not yet built in: auto-update, macOS build, code signing.

## Citing
If you use GroundFlow Pro in a report, paper or course, please cite it. GitHub's **Cite this repository** button (from [CITATION.cff](CITATION.cff)) gives APA and BibTeX formats.

## Contributing
Bug reports, sample datasets (with permission to share) and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md). Please report security issues privately as described in [SECURITY.md](SECURITY.md).

## Keywords
groundwater model · hydrogeology software · MODFLOW 6 · FloPy · kriging · water-table map · potentiometric surface · cross section · well log · aquifer · hydraulic conductivity · model calibration · sensitivity analysis · free · open source

## Support
GroundFlow Pro is free to use, modify and redistribute, including for commercial work. For questions and problems, [open an issue](https://github.com/rerickson/groundwater-analyzer/issues/new/choose); help is best-effort. Paid support, training or custom features may be available on request: open an issue titled "Support inquiry".

## License
Apache License 2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE). Third-party components and their licenses are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
