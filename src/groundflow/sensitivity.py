"""One-at-a-time sensitivity, composite scaled sensitivity (Hill & Tiedeman,
2007) and a K-recharge non-uniqueness check."""
from __future__ import annotations
from dataclasses import dataclass, replace, field
import numpy as np

from .flowmodel import FlowModel, Params, FT3D_TO_CFS
from .config import SensitivityOptions


@dataclass
class SensitivityResult:
    rows: list          # one dict per parameter
    css: dict
    k_recharge_check: dict
    base: dict
    notes: list = field(default_factory=list)

    def ranked(self):
        return sorted(self.rows, key=lambda r: -max(r["mean_dh"]))

    def most_sensitive(self):
        return max(self.css, key=self.css.get) if self.css else None

    def to_dict(self):
        return dict(rows=self.rows, css=self.css, k_recharge_check=self.k_recharge_check, base=self.base, notes=self.notes)


def _river_total(sol):
    return -sum(sol.budget["rivers"].values()) * FT3D_TO_CFS   # + = gain to rivers


def run_sensitivity(model: FlowModel, base: Params, opt: SensitivityOptions | None = None,
                    focus_ids=None, progress=None) -> SensitivityResult:
    opt = opt or SensitivityOptions()
    b0 = model.solve(base)
    ids = [p.id for p in model.obs]
    focus = [i for i, w in enumerate(ids) if focus_ids and w in focus_ids]

    lo, hi = opt.multiplier_lo, opt.multiplier_hi
    tests = []
    for z in range(model.n_zones):
        name = "K" if model.n_zones == 1 else f"K zone {z + 1}"
        tests.append((name, "x", lambda p, m, z=z: replace(p, k_zones=[k * (m if i == z else 1) for i, k in enumerate(p.k_zones)])))
    for r_i, r in enumerate(model.rivers):
        tests.append((f"{r['name']} conductance", "x",
                      lambda p, m, r_i=r_i: replace(p, river_cond=[c * (m if i == r_i else 1) for i, c in enumerate(p.river_cond)])))
        tests.append(("River stage", "+s", lambda p, d: replace(p, stage_shift=p.stage_shift + d)))
        tests.append(("River-bed depth", "x", lambda p, m: replace(p, bed_depth=p.bed_depth * m)))
    tests.append(("Recharge", "x", lambda p, m: replace(p, recharge=p.recharge * m)))
    tests.append(("Saturated thickness", "x", lambda p, m: replace(p, thickness=p.thickness * m)))
    for e in model.chd_edges:
        tests.append((f"{e} boundary head", "+b", lambda p, d, e=e: replace(p, chd_shift={**p.chd_shift, e: d})))
    if model.n_zones > 1:
        tests.append(("K-zone boundary location", "+z", lambda p, d: replace(p, zone_split_shift=d)))
    # de-duplicate stage/bed rows for multi-river models
    seen, uniq = set(), []
    for t in tests:
        if t[0] not in seen:
            uniq.append(t); seen.add(t[0])
    tests = uniq

    rows = []
    for k, (name, mode, fn) in enumerate(tests):
        if mode == "x":
            vals, labs = (lo, hi), (f"×{lo:g}", f"×{hi:g}")
        else:
            d = {"+s": opt.stage_shift_ft, "+b": opt.boundary_shift_ft, "+z": opt.zone_shift_m}[mode]
            unit = " m" if mode == "+z" else " ft"
            vals, labs = (-d, d), (f"{-d:+g}{unit}", f"{d:+g}{unit}")
        outs = [model.solve(fn(base, v)) for v in vals]
        rows.append(dict(
            parameter=name, low=labs[0], high=labs[1],
            mean_dh=[float(np.abs(o.sim_obs - b0.sim_obs).mean()) for o in outs],
            rmse=[o.rmse for o in outs],
            river_gain_cfs=[_river_total(o) for o in outs],
            focus_dh=[float((o.sim_obs[focus] - b0.sim_obs[focus]).mean()) if focus else None for o in outs],
            closure=[o.budget["closure"] for o in outs]))
        if progress:
            progress(k + 1, len(tests) + 4)

    # composite scaled sensitivities (continuous, multiplicative parameters)
    w = 1.0 / model.cfg.head_sd_ft ** 2
    cont = [(r[0], r[2]) for r in tests if r[1] == "x"]
    css = {}
    for name, fn in cont:
        s = model.solve(fn(base, 1.01)).sim_obs
        dss = (s - b0.sim_obs) / 0.01 * np.sqrt(w)
        css[name] = float(np.sqrt(np.mean(dss ** 2)))
    if progress:
        progress(len(tests) + 3, len(tests) + 4)

    kr = model.solve(replace(base, k_zones=[k * 2 for k in base.k_zones], recharge=base.recharge * 2))
    k_only = model.solve(replace(base, k_zones=[k * 2 for k in base.k_zones]))
    r_only = model.solve(replace(base, recharge=base.recharge * 2))
    dh = lambda s: float(np.abs(s.sim_obs - b0.sim_obs).mean())
    check = dict(description="All K values and recharge doubled together",
                 mean_dh=dh(kr), mean_dh_k_only=dh(k_only), mean_dh_recharge_only=dh(r_only), rmse=kr.rmse,
                 river_gain_cfs=_river_total(kr), base_river_gain_cfs=_river_total(b0))
    # compensating parameters: heads barely move but fluxes change a lot
    flux_change = abs(check["river_gain_cfs"] - check["base_river_gain_cfs"]) / max(abs(check["base_river_gain_cfs"]), 1e-9)
    check["non_unique"] = bool(check["mean_dh"] < 0.35 * check["mean_dh_recharge_only"] and flux_change > 0.5)
    notes = []
    if check["non_unique"]:
        notes.append(f"Heads cannot separate K from recharge: doubling both changes heads only "
                     f"{check['mean_dh']:.1f} ft but changes river gain from {check['base_river_gain_cfs']:.0f} to "
                     f"{check['river_gain_cfs']:.0f} cfs. A flux observation (e.g. stream baseflow gain) is needed.")
    insensitive = [r["parameter"] for r in rows if max(r["mean_dh"]) < 0.2]
    if insensitive:
        notes.append("Insensitive (defaults adequate): " + ", ".join(insensitive))
    if progress:
        progress(len(tests) + 4, len(tests) + 4)
    return SensitivityResult(rows=rows, css=css, k_recharge_check=check,
                             base=dict(rmse=b0.rmse, river_gain_cfs=_river_total(b0)), notes=notes)
