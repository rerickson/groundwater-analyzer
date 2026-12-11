# GroundFlow Pro — web version (local preview)

A browser front end on the same `groundflow` core library as the desktop app:

```
 web/ui  (React + TypeScript + Vite, Plotly charts)   http://localhost:5173
    │  /api/... (Vite dev proxy)
    ▼
 src/groundflow_server  (FastAPI, thin HTTP layer)      http://127.0.0.1:8000  (docs: /docs)
    │  calls
    ▼
 src/groundflow  (core: sections, kriging, flow model, sensitivity) — same code as the desktop app
```

The sample example is loaded automatically. Import of other workbooks comes later.

## Run on Windows (double-click)

1. **`Start-Web.bat`** opens two windows: the API server and the web UI, then your browser.
   - Or start them separately: `Start-Server.bat`, then `Start-UI.bat`.
2. First run only:
   - The server installs its Python packages into the repo's `.conda-build` environment (a few minutes).
   - The UI runs `npm install`. This needs **Node.js LTS**: install it from https://nodejs.org, or with `winget install OpenJS.NodeJS.LTS`.
3. The browser page waits for the server to finish starting, then loads the sample project.

Keep both windows open while you use the app. Press Ctrl+C in each window to stop.

## Run from a terminal

```bash
# API server (from the repo root)
pip install -e ".[web]"
python -m groundflow_server            # http://127.0.0.1:8000, interactive API docs at /docs

# Web UI (second terminal)
cd web/ui
npm install
npm run dev                            # http://localhost:5173
```

## What's in the UI
| Page | Shows |
|---|---|
| Data | Summary tiles, well/section-line map, data checks, sortable wells table |
| Cross sections | Stacked panels at a fixed vertical exaggeration (≤10×), lithology, screens, water levels, K; hover a well for its log |
| Water table | Kriged contours, flow arrows, wells coloured by measurement period, interior outliers flagged |
| Flow model | Simulated heads vs kriged surface, residual bubbles, river cells, simulated-vs-observed, residual histogram, parameters, water budget |
| Sensitivity | Tornado chart, effect on RMSE, composite scaled sensitivity, K–recharge check, table |
| Settings (right panel) | Same choices as the desktop app. **Apply**, then re-run the steps it marks as out of date |
| Export | Zip with the PDF report, figures, `results.json` and MODFLOW 6 files, built by the same `groundflow_viz` code as the desktop app |

## API (summary)
| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Server status |
| GET | `/api/examples` | Available example projects |
| POST | `/api/examples/sample/open` | Load the sample project. Returns the project id, wells, data checks and settings |
| GET | `/api/projects/{id}` | Project summary |
| PATCH | `/api/projects/{id}/config` | Change settings (clears results that depend on them) |
| GET | `/api/projects/{id}/sections` | Cross-section geometry |
| POST/GET | `/api/projects/{id}/water-table` | Run / fetch kriging |
| POST/GET | `/api/projects/{id}/model` | Run / fetch flow model and calibration |
| POST/GET | `/api/projects/{id}/sensitivity` | Run / fetch sensitivity analysis |
| GET | `/api/projects/{id}/results.json` | Full results (the same JSON as the desktop export) |
| GET | `/api/projects/{id}/export.zip` | Report bundle |

Projects are held in memory, so restarting the server clears them. The page reloads the example automatically.

## Notes for v2
- **Persistence:** add a database and file storage, plus user accounts, before hosting.
- **Long jobs:** a background job queue will be needed for large models. The sample project's full analysis currently runs in about 3 s.
- **Bundle size:** the UI bundle is about 5 MB (1.5 MB gzipped), mostly Plotly. A custom Plotly build would cut that.
