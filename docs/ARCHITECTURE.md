# Architecture

```
                ┌──────────────────────────────────────────────────────────┐
  v1 desktop    │ groundflow_app  (PySide6 UI, CLI)                        │
                │   main_window · widgets · workers(QThreadPool) · cli     │
                └───────────────┬───────────────────────┬──────────────────┘
                                │ calls                 │ renders
                ┌───────────────▼──────────┐  ┌─────────▼────────────────────┐
                │ groundflow.pipeline      │  │ groundflow_viz (matplotlib)  │
                │   Session = service layer│  │   sections · maps · model ·  │
                │   load/run/export, JSON  │  │   sensitivity · PDF report   │
                └───────────────┬──────────┘  └──────────────────────────────┘
  web API (groundflow_server) ─►│ FastAPI over the same Session; React UI in web/ui
                ┌───────────────▼──────────────────────────────────────────┐
                │ groundflow (core, no UI/plot imports — enforced by test) │
                │  io_excel · validate · lithology · config · sections ·   │
                │  watertable (kriging, LOO) · flowmodel (FD solver,       │
                │  calibration, budget) · sensitivity · export_mf6         │
                └──────────────────────────────────────────────────────────┘
```

## Rules
1. **Core is pure computation.** `groundflow` never imports matplotlib, PySide6, `groundflow_viz` or `groundflow_app` (`test_core_has_no_ui_or_plotting_dependencies`). Its dependencies are numpy, scipy, openpyxl and pykrige (flopy only for MODFLOW export).
2. **`Session` is the only API the UI uses.** A v2 web backend wraps the same methods (`load`, `build_sections`, `run_water_table`, `run_model`, `run_sensitivity`, `results_dict`) as HTTP endpoints. `results_dict()` is already JSON-safe.
3. **Settings live in `ProjectConfig`** (dataclasses ↔ JSON). The UI only edits the config; it never changes core state directly.
4. **Display is replaceable.** `groundflow_viz` builds `matplotlib.figure.Figure` objects (no pyplot), used for both the app and PDF/PNG export. A web front end could instead chart the JSON from `results_dict()`.
5. **Long work runs off the UI thread** (`workers.StepWorker`); figures are built on the UI thread when a step finishes.

## Units
Coordinates UTM metres; elevations, depths, heads in feet; K in ft/d; time in days. Budgets are reported in ft³/d, acre-ft/yr and cfs.

## Numerical model
Block-centred finite differences (same scheme as MODFLOW), harmonic-mean conductance, specified-head edges taken from the kriged water table, areal recharge, head-dependent river cells with bed bottom, Picard iteration for river connection. Verified against analytical solutions (recharge mound, linear flow) and checked for mass-balance closure in the test suite. `export_mf6` writes an equivalent MODFLOW 6 model for independent runs.

Calibration: regularised least squares on log K (by zone) and log river conductance, with priors from measured pumping-test K and observation weight 1/σ²(heads).

## Tests
`pytest` (36 tests, incl. 7 API tests): input parsing, validation messages, section ordering, kriging regression, analytical benchmarks, mass balance, calibration/sensitivity regression against the sample dataset, JSON/MF6 export, CLI, and a headless end-to-end GUI test with pytest-qt.
