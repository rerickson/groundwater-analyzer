"""Data-quality checks run after loading (no side effects)."""
from __future__ import annotations
import numpy as np
from .data import Project, Issue


def validate_project(p: Project, dup_tol_m: float = 5.0) -> list:
    out = list(p.issues)
    ws = [w for w in p.wells.values() if w.kind == "well"]
    # duplicates by location
    for i, a in enumerate(ws):
        for b in ws[i + 1:]:
            if np.hypot(a.x - b.x, a.y - b.y) < dup_tol_m:
                out.append(Issue("warning", f"{a.id} / {b.id}",
                                 "Same location; only the first is used for water-table contouring."))
    for w in ws:
        if w.head is None:
            out.append(Issue("info", w.id, "No usable water level; excluded from water-table analysis."))
        if w.screen and w.depth and w.screen[1] > w.depth + 0.5:
            out.append(Issue("warning", w.id, f"Screen bottom {w.screen[1]:g} ft is below total depth {w.depth:g} ft."))
        if w.k is not None and (w.k <= 0 or w.k > 1e5):
            out.append(Issue("warning", w.id, f"K = {w.k:g} ft/d is outside a plausible range."))
        if w.water_level_depth is not None and w.depth and w.water_level_depth > w.depth:
            out.append(Issue("warning", w.id, "Water level is deeper than the well."))
    years = [w.water_level_year for w in ws if w.water_level_year]
    if years and max(years) - min(years) > 5:
        out.append(Issue("warning", "water levels",
                         f"Water levels span {min(years)}-{max(years)}; contours are a composite, not a synoptic surface."))
    ks = np.array([w.k for w in ws if w.k])
    if len(ks) >= 5:
        lk = np.log(ks)
        for w in ws:
            if w.k and abs(np.log(w.k) - lk.mean()) > 2.5 * lk.std():
                out.append(Issue("warning", w.id, f"K = {w.k:g} ft/d is an outlier relative to other tests (log-space)."))
    # section sheets: wells listed out of order along the line
    for name, logs in p.sections.items():
        pts = np.array([[lw.x, lw.y] for lw in logs])
        if len(pts) < 3:
            continue
        c = pts - pts.mean(0)
        axis = np.linalg.svd(c, full_matrices=False)[2][0]
        proj = c @ axis
        if not (np.all(np.diff(proj) > 0) or np.all(np.diff(proj) < 0)):
            out.append(Issue("info", f"section {name}",
                             "Wells are not listed in order along the line; they are re-ordered by position."))
    return out
