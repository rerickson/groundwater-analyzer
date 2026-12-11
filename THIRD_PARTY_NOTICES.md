# Third-party notices

GroundFlow Pro is licensed under Apache-2.0 (see [LICENSE](LICENSE)). It depends on the
open-source components below, each under its own license. The Windows installer bundles
the runtime components; their license files are included in the installation folder
(`_internal\*.dist-info\`).

## Python runtime dependencies

| Component | Used for | License |
|---|---|---|
| [Python](https://www.python.org/) | Runtime (bundled in the installer) | PSF License |
| [NumPy](https://numpy.org/) | Arrays, linear algebra | BSD-3-Clause (plus bundled 0BSD, MIT, Zlib, CC0-1.0 parts) |
| [SciPy](https://scipy.org/) | Sparse solver, optimisation | BSD-3-Clause |
| [openpyxl](https://openpyxl.readthedocs.io/) | Reading `.xlsx` workbooks | MIT |
| [PyKrige](https://github.com/GeoStat-Framework/PyKrige) | Kriging | BSD-3-Clause |
| [Matplotlib](https://matplotlib.org/) | Figures and PDF report | Matplotlib License (PSF-based) |
| [adjustText](https://github.com/Phlya/adjustText) | Label placement | MIT |
| [FloPy](https://github.com/modflowpy/flopy) | MODFLOW 6 export | CC0-1.0 |
| [Qt for Python (PySide6)](https://doc.qt.io/qtforpython/) | Desktop UI | LGPL-3.0 (see below) |
| [FastAPI](https://fastapi.tiangolo.com/) | Web API (web version only) | MIT |
| [Uvicorn](https://www.uvicorn.org/) | Web server (web version only) | BSD-3-Clause |

MODFLOW 6 file formats are defined by the U.S. Geological Survey, which distributes
MODFLOW 6 as public-domain software. MODFLOW 6 itself is not bundled.

### Qt for Python (PySide6) — LGPL-3.0

The desktop app uses PySide6 and Qt under the GNU Lesser General Public License v3.
The installer ships them as separate, unmodified shared libraries in the `_internal`
folder, so you may replace them with your own compatible build. The LGPL-3.0 text is
included with the PySide6 files in the installation folder and is available at
<https://www.gnu.org/licenses/lgpl-3.0.html>. Qt source code is available from
<https://download.qt.io/>.

## Web UI dependencies (`web/ui`)

| Component | License |
|---|---|
| [React](https://react.dev/), React DOM | MIT |
| [Plotly.js](https://plotly.com/javascript/) (`plotly.js-dist-min`) | MIT |
| [react-plotly.js](https://github.com/plotly/react-plotly.js) | MIT |
| [Vite](https://vite.dev/), [TypeScript](https://www.typescriptlang.org/) (build tools only) | MIT, Apache-2.0 |

## Build tools (not redistributed)

PyInstaller (GPL-2.0-or-later with an exception that permits bundling applications under
any license), WiX Toolset 5 (MS-RL), pytest (MIT).
