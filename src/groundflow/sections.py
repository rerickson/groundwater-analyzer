"""Cross-section geometry: orders logs along the line, computes distances and
interpolated unit contacts. Output is numeric only (plotted by groundflow_viz)."""
from __future__ import annotations
from dataclasses import dataclass, field
import numpy as np

from .data import Project, FT_PER_M
from . import lithology


@dataclass
class SectionWell:
    id: str
    d_ft: float
    ground: float
    intervals: list            # list[Interval] (depths)
    is_water: bool
    swl_elev: float | None
    screen: tuple | None
    open_end: bool
    k: float | None

    @property
    def td_elev(self):
        return self.ground - (self.intervals[-1].bottom if self.intervals else 0.0)


@dataclass
class Section:
    name: str
    ends: tuple                 # ("A  (West)", "A'  (East)")
    wells: list                 # list[SectionWell], ordered along line
    length_ft: float
    xs: np.ndarray              # distance grid, ft
    ground: np.ndarray          # ground surface on xs (incl. stream points)
    layers: list                # [(unit, top_elev_arr, bottom_elev_arr)] for cap units
    td_surface: np.ndarray      # bottom of wells interpolated
    water_table: list           # [(d_ft, elev)]
    notes: list = field(default_factory=list)

    def panels(self, panel_ft: float):
        n = max(1, int(np.ceil(self.length_ft / panel_ft - 1e-9)))
        return [(i * panel_ft, min((i + 1) * panel_ft, self.length_ft)) for i in range(n)]

    def to_dict(self):
        return dict(name=self.name, ends=self.ends, length_ft=self.length_ft,
                    wells=[dict(id=w.id, d_ft=w.d_ft, ground=w.ground, is_water=w.is_water, swl_elev=w.swl_elev,
                                td_elev=w.td_elev, screen=w.screen, open_end=w.open_end, k=w.k,
                                intervals=[dict(top=i.top, bottom=i.bottom, unit=i.unit) for i in w.intervals])
                           for w in self.wells],
                    water_table=self.water_table, notes=self.notes)


def _direction_names(v):
    ang = np.degrees(np.arctan2(v[1], v[0])) % 360   # direction of increasing distance
    names = ["East", "Northeast", "North", "Northwest", "West", "Southwest", "South", "Southeast"]
    fwd = names[int(((ang + 22.5) % 360) // 45)]
    back = names[int(((ang + 180 + 22.5) % 360) // 45)]
    return back, fwd


def build_section(project: Project, name: str, letter: str = "A", n_grid: int = 1200) -> Section:
    logs = project.sections[name]
    pts = np.array([[lw.x, lw.y] for lw in logs], float)
    c = pts - pts.mean(0)
    axis = np.linalg.svd(c, full_matrices=False)[2][0]
    # orient: west->east for E-W lines, south->north for N-S lines
    if abs(axis[0]) >= abs(axis[1]):
        axis = axis if axis[0] > 0 else -axis
    else:
        axis = axis if axis[1] > 0 else -axis
    order = np.argsort(c @ axis)
    logs = [logs[i] for i in order]

    wells, d = [], 0.0
    prev = None
    for lw in logs:
        if prev is not None:
            d += np.hypot(lw.x - prev.x, lw.y - prev.y) * FT_PER_M
        w = project.wells.get(lw.id)
        wells.append(SectionWell(
            id=lw.id, d_ft=d, ground=lw.ground_elev, intervals=lw.intervals, is_water=lw.is_water,
            swl_elev=(lw.ground_elev - lw.swl_depth) if lw.swl_depth is not None else None,
            screen=w.screen if w else None, open_end=w.open_end if w else False, k=w.k if w else None))
        prev = lw

    D = np.array([w.d_ft for w in wells])
    lw_ = [w for w in wells if not w.is_water and w.intervals]
    dl = np.array([w.d_ft for w in lw_])
    gs = np.array([w.ground for w in lw_])
    xs = np.linspace(dl.min(), dl.max(), n_grid)
    gall = np.interp(xs, D, [w.ground for w in wells])

    def cap_thick(w, unit):
        t = 0.0
        for iv in w.intervals:
            if iv.unit == lithology.AQUIFER:
                break
            if iv.unit == unit:
                t += iv.bottom - iv.top
        return t

    layers, top, cum = [], gall.copy(), np.zeros(len(lw_))
    for u in lithology.STRAT_ORDER[:-1]:
        cum = cum + np.array([cap_thick(w, u) for w in lw_])
        bot = np.minimum(np.interp(xs, dl, gs - cum), gall)
        if (top - bot).max() > 0.05:
            layers.append((u, top.copy(), bot.copy()))
        top = bot
    layers.append((lithology.AQUIFER, top.copy(), None))
    td = np.interp(xs, dl, [w.td_elev for w in lw_])

    wt = [(w.d_ft, w.ground if w.is_water else w.swl_elev) for w in wells if w.is_water or w.swl_elev is not None]
    back, fwd = _direction_names(axis)
    notes = []
    basal = [w.id for w in lw_ if w.intervals[-1].unit != lithology.AQUIFER]
    if basal:
        notes.append("Non-aquifer material at bottom of: " + ", ".join(basal))
    return Section(name=name, ends=(f"{letter}  ({back})", f"{letter}'  ({fwd})"), wells=wells,
                   length_ft=float(D.max()), xs=xs, ground=gall, layers=layers, td_surface=td,
                   water_table=wt, notes=notes)
