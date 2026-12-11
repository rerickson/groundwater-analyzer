"""Export everything for a session: PDF report, PNGs, results JSON, MODFLOW 6 files."""
from __future__ import annotations
import datetime as dt
import os
import shutil

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure

from groundflow.pipeline import Session
from groundflow import __version__
from .section_plot import figure_section
from .map_plot import figure_location_map, figure_water_table
from .model_plot import figure_model, figure_sensitivity


def all_figures(s: Session):
    figs = []
    if s.sections:
        figs.append(("location_map", figure_location_map(s.project, s.sections)))
        for name, sec in s.sections.items():
            figs.append((f"section_{name}", figure_section(sec, ve=s.config.section_ve, panel_ft=s.config.section_panel_ft)))
    if s.water_table:
        figs.append(("water_table", figure_water_table(s.project, s.water_table, s.config.water_table.contour_interval_ft)))
    if s.calibration:
        figs.append(("flow_model", figure_model(s.model, s.calibration)))
    if s.sensitivity:
        figs.append(("sensitivity", figure_sensitivity(s.sensitivity)))
    return figs


def _cover(s: Session) -> Figure:
    fig = Figure(figsize=(11, 8.5))
    fig.text(0.08, 0.9, f"{s.project.name} — hydrogeologic analysis", fontsize=20, fontweight="bold")
    fig.text(0.08, 0.86, f"GroundFlow Pro {__version__} · generated {dt.date.today().isoformat()} · source: "
             f"{os.path.basename(s.config.workbook)}", fontsize=10, color="#555")
    lines = ["DATA CHECKS"]
    sev = {"error": "✖", "warning": "▲", "info": "·"}
    for i in s.issues[:28]:
        lines.append(f"  {sev.get(i.severity, '-')} {i.where}: {i.message}"[:150])
    if len(s.issues) > 28:
        lines.append(f"  … {len(s.issues) - 28} more in results.json")
    if s.sensitivity:
        lines += ["", "SENSITIVITY", f"  Most sensitive parameter (CSS): {s.sensitivity.most_sensitive()}"]
        lines += ["  " + n for n in s.sensitivity.notes]
    lines += ["", "Screening-level analysis. Results depend on stated assumptions and must be reviewed by a "
              "qualified hydrogeologist before use."]
    fig.text(0.08, 0.80, "\n".join(lines), fontsize=8.5, va="top", family="monospace")
    return fig


def export_session(s: Session, outdir: str, png=True, mf6=True) -> list:
    os.makedirs(outdir, exist_ok=True)
    written = []
    figs = all_figures(s)
    pdf_path = os.path.join(outdir, f"{s.project.name}_report.pdf")
    with PdfPages(pdf_path) as pdf:
        c = _cover(s); FigureCanvasAgg(c); pdf.savefig(c)
        for name, f in figs:
            FigureCanvasAgg(f)
            pdf.savefig(f, bbox_inches="tight")
            if png:
                p = os.path.join(outdir, f"{name}.png")
                f.savefig(p, dpi=150, bbox_inches="tight"); written.append(p)
    written.insert(0, pdf_path)
    res = os.path.join(outdir, "results.json"); s.save_results(res); written.append(res)
    cfgp = os.path.join(outdir, "project.gfp.json"); s.config.save(cfgp); written.append(cfgp)
    if mf6 and s.calibration:
        try:
            from groundflow.export_mf6 import export_mf6
            folder = os.path.join(outdir, "MODFLOW6")
            export_mf6(s.model, s.calibration.solution.params, folder, name="model")
            shutil.make_archive(folder, "zip", folder)
            written.append(folder + ".zip")
        except ImportError:
            pass
    return written
