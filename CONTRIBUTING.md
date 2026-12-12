# Contributing to GroundFlow Pro

Thanks for your interest! Questions, bug reports, feature ideas, sample datasets and pull requests are all welcome.

## Asking a question
Open an issue and pick **Question**. Nothing is too basic to ask.

## Reporting a bug
Open an issue with:
- what you did (menu steps or CLI command), what you expected, and what happened;
- the version (Help ▸ About) and your OS;
- if you can, a workbook that reproduces it. **Remove or anonymize owner names and exact
  well locations before sharing data** — issues are public.

## Development setup
Requires Python 3.10+ (and Node.js LTS for the web UI).

```bash
python -m venv .venv
. .venv/bin/activate                  # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
QT_QPA_PLATFORM=offscreen pytest -q   # Windows PowerShell: $env:QT_QPA_PLATFORM="offscreen"; pytest -q
```

Web UI:
```bash
python -m groundflow_server           # API on http://127.0.0.1:8000
cd web/ui && npm install && npm run dev
```

## Pull requests
- Keep changes focused; one topic per PR.
- Add or update tests for behaviour changes. `pytest` must pass.
- Respect the architecture rules in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): the core
  `groundflow` package must not import UI or plotting code.
- Numerical changes (kriging, solver, calibration) should explain the method and show the
  effect on the sample-dataset regression tests or an analytical benchmark.
- Update `CHANGELOG.md` under "Unreleased".

## License of contributions
GroundFlow Pro is licensed under Apache-2.0. By submitting a contribution you agree that it is
licensed under the same terms (Apache-2.0, section 5), and that you have the right to submit it.

## Code of conduct
This project follows the [Code of Conduct](CODE_OF_CONDUCT.md).
