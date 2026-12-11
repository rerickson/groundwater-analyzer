"""Command-line entry point.

    groundflow                      # start the desktop app
    groundflow gui [workbook]       # same, optionally opening a workbook
    groundflow run WORKBOOK [-c project.gfp.json] [-o OUTDIR] [--no-sensitivity]
    groundflow check WORKBOOK       # data checks only
"""
from __future__ import annotations
import argparse
import os
import sys


def _cmd_run(a):
    import matplotlib
    matplotlib.use("Agg")
    from groundflow.config import ProjectConfig
    from groundflow.pipeline import Session
    from groundflow_viz import export_session
    cfg = ProjectConfig.load(a.config) if a.config else ProjectConfig()
    s = Session(cfg)
    summ = s.load(a.workbook)
    print(f"Loaded {summ}")
    for i in s.issues:
        print(f"  [{i.severity}] {i.where}: {i.message}")
    s.build_sections()
    wt = s.run_water_table()
    print(f"Water table: {wt['n_used']} wells, LOO RMSE {wt['loo_rmse_ft']:.1f} ft")
    m = s.run_model()
    print(f"Model: RMSE {m['stats']['rmse_ft']:.2f} ft, params {', '.join(f'{k}={v:,.0f}' for k, v in m['params'].items())}")
    if not a.no_sensitivity:
        s.run_sensitivity()
        print(f"Most sensitive parameter: {s.sensitivity.most_sensitive()}")
        for n in s.sensitivity.notes:
            print("  • " + n)
    out = a.out or os.path.splitext(os.path.basename(a.workbook))[0] + "_groundflow"
    files = export_session(s, out)
    print("Wrote:\n  " + "\n  ".join(files))
    return 0


def _cmd_check(a):
    from groundflow import load_project, validate_project
    p = load_project(a.workbook)
    print(p.summary())
    issues = validate_project(p)
    for i in issues:
        print(f"[{i.severity}] {i.where}: {i.message}")
    return 1 if any(i.severity == "error" for i in issues) else 0


def _cmd_gui(a):
    from PySide6.QtWidgets import QApplication
    from .main_window import MainWindow
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName("GroundFlow Pro"); app.setOrganizationName("GroundFlow Pro")
    w = MainWindow(); w.show()
    f = getattr(a, "workbook", None)
    if f:
        (w.open_project if f.lower().endswith(".json") else w.open_workbook)(f)
    return app.exec()


def main(argv=None):
    ap = argparse.ArgumentParser(prog="groundflow", description="GroundFlow Pro groundwater analysis (proof of concept)")
    sub = ap.add_subparsers(dest="cmd")
    g = sub.add_parser("gui", help="start the desktop app"); g.add_argument("workbook", nargs="?", help="workbook (.xlsx) or project (.gfp.json)")
    r = sub.add_parser("run", help="run everything headless and export results")
    r.add_argument("workbook"); r.add_argument("-c", "--config"); r.add_argument("-o", "--out")
    r.add_argument("--no-sensitivity", action="store_true")
    c = sub.add_parser("check", help="run data checks only"); c.add_argument("workbook")
    a = ap.parse_args(argv)
    if a.cmd == "run":
        return _cmd_run(a)
    if a.cmd == "check":
        return _cmd_check(a)
    return _cmd_gui(a)


if __name__ == "__main__":
    sys.exit(main())
