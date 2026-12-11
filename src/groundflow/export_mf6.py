"""Write MODFLOW 6 input files for a solved FlowModel (requires flopy)."""
from __future__ import annotations
import os
import numpy as np

from .data import FT_PER_M
from .flowmodel import FlowModel, Params


def export_mf6(model: FlowModel, p: Params, folder: str, name: str = "groundflow") -> list:
    import flopy   # optional dependency
    os.makedirs(folder, exist_ok=True)
    sim = flopy.mf6.MFSimulation(sim_name=name, sim_ws=folder, exe_name="mf6")
    flopy.mf6.ModflowTdis(sim, time_units="days", nper=1, perioddata=[(1.0, 1, 1.0)])
    gwf = flopy.mf6.ModflowGwf(sim, modelname=name, save_flows=True)
    flopy.mf6.ModflowIms(sim, complexity="SIMPLE", outer_dvclose=1e-4, inner_dvclose=1e-6)
    top = model.ground
    flopy.mf6.ModflowGwfdis(gwf, length_units="feet", nlay=1, nrow=model.nr, ncol=model.nc, delr=model.dft,
                            delc=model.dft, top=top, botm=[top - p.thickness],
                            xorigin=model.X0 * FT_PER_M, yorigin=model.Y0 * FT_PER_M)
    k = np.asarray(p.k_zones)[model.zone_array(p.zone_split_shift)]
    flopy.mf6.ModflowGwfnpf(gwf, icelltype=0, k=k, save_specific_discharge=True)
    flopy.mf6.ModflowGwfic(gwf, strt=model.h_krig)
    hchd = model.h_krig.copy()
    for e, m in model._edge_masks.items():
        hchd[m] += p.chd_shift.get(e, 0.0)
    flopy.mf6.ModflowGwfchd(gwf, stress_period_data=[[(0, i, j), float(hchd[i, j])]
                                                     for i, j in zip(*np.nonzero(model.chd))])
    flopy.mf6.ModflowGwfrcha(gwf, recharge=p.recharge)
    spd = []
    for r, c in zip(model.rivers, p.river_cond):
        for (i, j), st in zip(r["cells"], r["stage"] + p.stage_shift):
            spd.append([(0, int(i), int(j)), float(st), float(c), float(st - p.bed_depth)])
    if spd:
        flopy.mf6.ModflowGwfriv(gwf, stress_period_data=spd)
    cont = {"heads.csv": [(o.id.replace(" ", "_")[:40], "HEAD",
                           (0, int((model.Y1 - o.y) // model.D), int((o.x - model.X0) // model.D))) for o in model.obs]}
    flopy.mf6.ModflowUtlobs(gwf, continuous=cont)
    flopy.mf6.ModflowGwfoc(gwf, head_filerecord=f"{name}.hds", budget_filerecord=f"{name}.cbc",
                           saverecord=[("HEAD", "ALL"), ("BUDGET", "ALL")], printrecord=[("BUDGET", "ALL")])
    sim.write_simulation(silent=True)
    sol = model.solve(p)
    np.savetxt(os.path.join(folder, "groundflow_solver_heads.txt"), sol.head, fmt="%.3f")
    with open(os.path.join(folder, "README.txt"), "w") as f:
        f.write(f"""MODFLOW 6 model exported by GroundFlow Pro (feet, days).
Run `mf6` in this folder. Compare heads in {name}.hds with groundflow_solver_heads.txt
(GroundFlow Pro's internal solver); they should agree to within solver tolerance.
Grid {model.nr} x {model.nc}, cell {model.dft:.1f} ft; origin X={model.X0} m, Y={model.Y0} m (UTM; DIS uses ft).
K by zone (ft/d): {', '.join(f'{x:.1f}' for x in p.k_zones)}; thickness {p.thickness:g} ft; recharge {p.recharge:.6f} ft/d.
Specified-head edges: {', '.join(model.chd_edges)}. Rivers: {', '.join(r['name'] for r in model.rivers) or 'none'}.
""")
    return sorted(os.listdir(folder))
