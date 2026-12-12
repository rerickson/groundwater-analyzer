# Changelog

All notable changes are listed here. Versions follow [Semantic Versioning](https://semver.org/).

## Unreleased

## 0.1.0 — 2026-12-11 (first open-source release)
- Released as open source under the Apache License 2.0.
- Replaced the example dataset with an anonymized sample (`examples/Sample_Wells.xlsx`,
  `examples/sample.gfp.json`); the web API example key is now `sample`.
- Added `THIRD_PARTY_NOTICES.md`, contributing guide, security policy and GitHub Actions CI.
- Build scripts create the conda environment from conda-forge.
- Release workflow builds the Windows MSI and attaches it to a GitHub Release; project website on GitHub Pages.
- Includes the proof-of-concept features (2026-11-28): data checks, cross sections, kriged water table, calibrated 2D flow
  model, sensitivity analysis, PDF/PNG/JSON/MODFLOW 6 export; PySide6 desktop app, CLI,
  FastAPI + React web preview, Windows MSI installer.
