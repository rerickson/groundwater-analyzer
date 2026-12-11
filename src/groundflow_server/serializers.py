"""Turn groundflow core results into compact, chart-ready JSON.

Only reshaping happens here (downsampling, masking, rounding, unit conversion
for display). All hydrogeologic computation stays in the `groundflow` core.
"""
from __future__ import annotations
import math
import numpy as np

from groundflow import lithology
from groundflow.flowmodel import FT3D_TO_AFY, FT3D_TO_CFS


def _r(v, nd=2):
    if v is None:
        return None
    if isinstance(v, (float, np.floating)):
        if not math.isfinite(float(v)):
            return None
        return round(float(v), nd)
    return v


def _arr(a, nd=2):
    return [_r(float(x), nd) for x in np.asarray(a).ravel()]


def _grid(z, mask=None, nd=2):
    z = np.asarray(z, float)
    out = []
    for i in range(z.shape[0]):
        row = []
        for j in range(z.shape[1]):
            row.append(None if (mask is not None and not mask[i, j]) or not math.isfinite(z[i, j]) else round(z[i, j], nd))
        out.append(row)
    return out


def units_legend():
    return [{"code": c, "name": n} for c, n in lithology.UNITS.items()]


def project_payload(session):
    p = session.project
    wells = []
    for w in p.wells.values():
        wells.append(dict(id=w.id, kind=w.kind, x=_r(w.x, 1), y=_r(w.y, 1), ground_elev=_r(w.ground_elev),
                          depth=_r(w.depth), wl_depth=_r(w.water_level_depth), head=_r(w.head),
                          wl_year=w.water_level_year, k=_r(w.k), screen=list(w.screen) if w.screen else None,
                          open_end=w.open_end, owner=w.owner, remarks=w.remarks))
    order = {"error": 0, "warning": 1, "info": 2}
    issues = sorted([i.to_dict() for i in session.issues], key=lambda i: order.get(i["severity"], 3))
    return dict(summary=p.summary(), wells=wells, issues=issues, config=session.config.to_dict(),
                units=units_legend(),
                section_lines={name: [dict(id=lw.id, x=_r(lw.x, 1), y=_r(lw.y, 1)) for lw in logs]
                               for name, logs in p.sections.items()},
                status=status(session))


def status(session):
    return dict(sections=bool(session.sections), water_table=session.water_table is not None,
                model=session.calibration is not None, sensitivity=session.sensitivity is not None)


def sections_payload(session, max_points=450):
    out = []
    for name, s in session.sections.items():
        idx = np.unique(np.linspace(0, len(s.xs) - 1, min(max_points, len(s.xs))).round().astype(int))
        layers = []
        for u, top, bot in s.layers:
            layers.append(dict(unit=u, top=_arr(top[idx]), bottom=None if bot is None else _arr(bot[idx])))
        out.append(dict(
            name=name, ends=list(s.ends), length_ft=_r(s.length_ft, 1),
            xs=_arr(s.xs[idx], 1), ground=_arr(s.ground[idx]), td=_arr(s.td_surface[idx]), layers=layers,
            water_table=[[_r(d, 1), _r(e)] for d, e in s.water_table],
            wells=[dict(id=w.id, d_ft=_r(w.d_ft, 1), ground=_r(w.ground), is_water=w.is_water,
                        swl_elev=_r(w.swl_elev), td_elev=_r(w.td_elev), k=_r(w.k), open_end=w.open_end,
                        screen=list(w.screen) if w.screen else None,
                        intervals=[dict(top=_r(i.top), bottom=_r(i.bottom), unit=i.unit, raw=i.raw) for i in w.intervals])
                   for w in s.wells],
            notes=s.notes))
    return dict(sections=out, ve=session.config.section_ve, panel_ft=session.config.section_panel_ft)


def water_table_payload(session):
    wt = session.water_table
    pts = [dict(id=p.id, x_km=_r(p.x / 1000, 4), y_km=_r(p.y / 1000, 4), head=_r(p.head), year=p.year, kind=p.kind,
                used=p.used, reason=p.reason, residual=_r(p.residual), flagged=p.flagged, on_hull=p.on_hull)
           for p in wt.points]
    return dict(gx_km=_arr(wt.gx / 1000, 4), gy_km=_arr(wt.gy / 1000, 4), z=_grid(wt.z, wt.inside),
                points=pts, summary=wt.summary(), interval=session.config.water_table.contour_interval_ft)


def model_payload(session):
    m, cal = session.model, session.calibration
    sol = cal.solution
    summ = session.model_summary()
    rivers = [dict(name=r["name"], x_km=_arr(m.xc[r["cells"][:, 1]] / 1000, 4), y_km=_arr(m.yc[r["cells"][:, 0]] / 1000, 4))
              for r in m.rivers if len(r["cells"])]
    edges = {}
    for e, mask in m._edge_masks.items():
        ii, jj = np.nonzero(mask)
        edges[e] = dict(x_km=_arr(m.xc[jj] / 1000, 4), y_km=_arr(m.yc[ii] / 1000, 4))
    obs = [dict(id=o.id, x_km=_r(o.x / 1000, 4), y_km=_r(o.y / 1000, 4), observed=_r(o.head), simulated=_r(s),
                residual=_r(r)) for o, s, r in zip(m.obs, sol.sim_obs, sol.residuals)]
    p = sol.params
    b = sol.budget
    budget_rows = [dict(item="Recharge", afy=_r(b["recharge"] * FT3D_TO_AFY, 0))]
    budget_rows += [dict(item=f"{k} boundary", afy=_r(v * FT3D_TO_AFY, 0)) for k, v in b["edges"].items()]
    budget_rows += [dict(item=k, afy=_r(v * FT3D_TO_AFY, 0), cfs=_r(-v * FT3D_TO_CFS, 1)) for k, v in b["rivers"].items()]
    return dict(
        xc_km=_arr(m.xc / 1000, 4), yc_km=_arr(m.yc / 1000, 4), head=_grid(sol.head), observed_surface=_grid(m.h_krig),
        rivers=rivers, edges=edges, k_split=m.cfg.k_split, obs=obs,
        params=[dict(name=lab, value=_r(v, 1), prior=_r(pr, 1), unit="ft/d" if lab.startswith("K") else "ft²/d per cell")
                for lab, v, pr in zip(cal.labels, np.exp(p.vector()), np.exp(cal.priors))],
        fixed=dict(recharge_in_yr=_r(p.recharge * 12 * 365.25, 2), thickness_ft=_r(p.thickness, 1), bed_depth_ft=_r(p.bed_depth, 2)),
        stats={k: (_r(v, 3) if not isinstance(v, dict) else None) for k, v in cal.stats.items() if k != "residuals"},
        budget=budget_rows, closure_ft3d=_r(b["closure"], 6),
        grid=summ["model"]["grid"], chd_edges=m.chd_edges,
        head_sd_ft=m.cfg.head_sd_ft)


def sensitivity_payload(session):
    sr = session.sensitivity
    rows = []
    for r in sr.ranked():
        rows.append(dict(parameter=r["parameter"], low=r["low"], high=r["high"],
                         mean_dh=[_r(v, 3) for v in r["mean_dh"]], rmse=[_r(v, 3) for v in r["rmse"]],
                         river_gain_cfs=[_r(v, 1) for v in r["river_gain_cfs"]]))
    return dict(rows=rows, css=[dict(parameter=k, css=_r(v, 3)) for k, v in sorted(sr.css.items(), key=lambda kv: -kv[1])],
                most_sensitive=sr.most_sensitive(), notes=sr.notes,
                k_recharge_check={k: _r(v, 3) if isinstance(v, float) else v for k, v in sr.k_recharge_check.items()},
                base={k: _r(v, 3) for k, v in sr.base.items()})
