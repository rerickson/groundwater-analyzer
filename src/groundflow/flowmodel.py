"""2D steady-state, single-layer (confined-equivalent) groundwater flow model.

Block-centred finite differences (same scheme as MODFLOW), harmonic-mean
inter-cell conductance, specified-head edges, areal recharge and head-dependent
river cells. Units: feet and days; grid geometry in UTM metres.
"""
from __future__ import annotations
from dataclasses import dataclass, field, replace
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spl
from scipy.optimize import least_squares
from pykrige.uk import UniversalKriging

from .data import Project, FT_PER_M
from .config import ModelConfig
from .watertable import WaterTableResult, merge_coincident

FT3D_TO_AFY = 365.25 / 43560.0
FT3D_TO_CFS = 1 / 86400.0


@dataclass
class Params:
    k_zones: list            # ft/d, one per zone
    river_cond: list         # ft2/d per cell, one per river
    recharge: float          # ft/d
    thickness: float         # ft
    bed_depth: float = 5.0   # ft below stage
    stage_shift: float = 0.0
    chd_shift: dict = field(default_factory=dict)   # {"W": +10, ...}
    zone_split_shift: float = 0.0                   # m

    def vector(self):
        return np.log(np.r_[self.k_zones, self.river_cond])


@dataclass
class Solution:
    head: np.ndarray
    params: Params
    sim_obs: np.ndarray
    residuals: np.ndarray
    budget: dict

    @property
    def rmse(self):
        return float(np.sqrt(np.mean(self.residuals ** 2)))


@dataclass
class CalibrationResult:
    solution: Solution
    std_err_ln: list
    priors: list
    labels: list
    stats: dict

    def to_dict(self):
        s = self.solution
        return dict(params=dict(zip(self.labels, np.exp(s.params.vector()).tolist())),
                    std_err_ln=dict(zip(self.labels, self.std_err_ln)),
                    priors=dict(zip(self.labels, np.exp(self.priors).tolist())),
                    stats=self.stats, budget=s.budget)


class FlowModel:
    def __init__(self, project: Project, wt: WaterTableResult, cfg: ModelConfig | None = None):
        self.project, self.wt, self.cfg = project, wt, (cfg or ModelConfig())
        c = self.cfg
        obs = [p for p in wt.points if p.used and p.kind == "well"]
        self.obs = obs
        ox = np.array([p.x for p in obs]); oy = np.array([p.y for p in obs])
        self.obs_head = np.array([p.head for p in obs])
        D = c.cell_m
        if c.bounds:
            x0, x1, y0, y1 = c.bounds
        else:
            x0, x1 = ox.min() - c.margin_m, ox.max() + c.margin_m
            y0, y1 = oy.min() - c.margin_m, oy.max() + c.margin_m
        x0 = np.floor(x0 / D) * D; y0 = np.floor(y0 / D) * D
        x1 = np.ceil(x1 / D) * D; y1 = np.ceil(y1 / D) * D
        self.X0, self.X1, self.Y0, self.Y1, self.D = x0, x1, y0, y1, D
        self.nc = int(round((x1 - x0) / D)); self.nr = int(round((y1 - y0) / D))
        self.xc = x0 + D * (np.arange(self.nc) + 0.5)
        self.yc = y1 - D * (np.arange(self.nr) + 0.5)            # row 0 = north
        self.XC, self.YC = np.meshgrid(self.xc, self.yc)
        self.dft = D * FT_PER_M

        # boundary/initial heads from the kriged water table
        self.h_krig = wt.sample(self.XC.ravel(), self.YC.ravel()).reshape(self.nr, self.nc)
        # ground surface (model top for export)
        gw = [w for w in project.wells.values() if w.kind == "well" and w.ground_elev is not None]
        gx, gyv, gz = merge_coincident([w.x for w in gw], [w.y for w in gw], [w.ground_elev for w in gw])
        # centre coordinates (km): raw UTM values in the linear drift make the system ill-conditioned
        cx, cy = gx.mean(), gyv.mean()
        ukg = UniversalKriging((gx - cx) / 1000, (gyv - cy) / 1000, gz, variogram_model="linear",
                               drift_terms=["regional_linear"])
        g, _ = ukg.execute("points", (self.XC.ravel() - cx) / 1000, (self.YC.ravel() - cy) / 1000)
        self.ground = np.asarray(g).reshape(self.nr, self.nc)

        # specified-head edges
        if c.chd_edges:
            edges = list(c.chd_edges)
        else:
            az = wt.flow_azimuth_deg
            edges = ["W", "E"] if (45 <= az <= 135 or 225 <= az <= 315) else ["N", "S"]
        self.chd_edges = edges
        self.chd = np.zeros((self.nr, self.nc), bool)
        self._edge_masks = {}
        for e in edges:
            m = np.zeros_like(self.chd)
            {"W": lambda: m.__setitem__((slice(None), 0), True), "E": lambda: m.__setitem__((slice(None), -1), True),
             "N": lambda: m.__setitem__((0, slice(None)), True), "S": lambda: m.__setitem__((-1, slice(None)), True)}[e]()
            self._edge_masks[e] = m
            self.chd |= m

        # rivers
        self.rivers = []
        for rd in c.rivers:
            pts = []
            for pid in rd.points:
                w = project.wells.get(pid)
                if w is None or w.ground_elev is None:
                    raise ValueError(f"River '{rd.name}': point '{pid}' not found or has no elevation.")
                pts.append((w.x, w.y, w.ground_elev))
            cells = {}
            for (ax, ay, az_), (bx, by, bz) in zip(pts[:-1], pts[1:]):
                for t in np.linspace(0, 1, 4000):
                    x = ax + (bx - ax) * t; y = ay + (by - ay) * t
                    j = int((x - x0) // D); i = int((y1 - y) // D)
                    if 0 <= i < self.nr and 0 <= j < self.nc and not self.chd[i, j]:
                        cells.setdefault((i, j), az_ + (bz - az_) * t)
            self.rivers.append(dict(name=rd.name, cells=np.array(list(cells.keys()), int),
                                    stage=np.array(list(cells.values())), def_=rd))

        # zones
        self._zone_base = c.k_split
        self.n_zones = 2 if c.k_split else 1
        # observation sampling weights (bilinear)
        self._obs_w = [self._bilinear_weights(p.x, p.y) for p in obs]
        self._idx = np.arange(self.nr * self.nc).reshape(self.nr, self.nc)

    # ------------------------------------------------------------------ helpers
    def zone_array(self, shift=0.0):
        if not self._zone_base:
            return np.zeros((self.nr, self.nc), int)
        ax = self._zone_base.get("axis", "x")
        v = self._zone_base["value"] + shift
        return ((self.XC if ax == "x" else self.YC) >= v).astype(int)

    def _bilinear_weights(self, x, y):
        fj = (x - self.X0) / self.D - 0.5; fi = (self.Y1 - y) / self.D - 0.5
        j = int(np.clip(np.floor(fj), 0, self.nc - 2)); i = int(np.clip(np.floor(fi), 0, self.nr - 2))
        tx, ty = fj - j, fi - i
        return [(i, j, (1 - tx) * (1 - ty)), (i, j + 1, tx * (1 - ty)), (i + 1, j, (1 - tx) * ty), (i + 1, j + 1, tx * ty)]

    def sample_obs(self, h):
        return np.array([sum(h[i, j] * w for i, j, w in ws) for ws in self._obs_w])

    def measured_k_priors(self):
        zones = self.zone_array()
        out = []
        for z in range(self.n_zones):
            ks = []
            for w in self.project.wells.values():
                if w.k and w.kind == "well":
                    j = int(np.clip((w.x - self.X0) // self.D, 0, self.nc - 1))
                    i = int(np.clip((self.Y1 - w.y) // self.D, 0, self.nr - 1))
                    if zones[i, j] == z:
                        ks.append(w.k)
            out.append(float(np.exp(np.mean(np.log(ks)))) if ks else 100.0)
        return out

    def default_params(self):
        c = self.cfg
        return Params(k_zones=self.measured_k_priors(), river_cond=[r["def_"].conductance for r in self.rivers],
                      recharge=c.recharge_in_yr / 12 / 365.25, thickness=c.thickness_ft,
                      bed_depth=(self.rivers[0]["def_"].bed_depth_ft if self.rivers else 5.0))

    # ------------------------------------------------------------------ solver
    def solve(self, p: Params, wells=(), max_iter=40, tol=1e-5) -> Solution:
        nr, nc, n = self.nr, self.nc, self.nr * self.nc
        zones = self.zone_array(p.zone_split_shift)
        T = np.asarray(p.k_zones, float)[zones] * p.thickness
        idx = self._idx
        rows, cols, vals = [], [], []
        diag = np.zeros(n)
        for di, dj in ((0, 1), (1, 0)):
            a = idx[:nr - di, :nc - dj].ravel(); b = idx[di:, dj:].ravel()
            Ta, Tb = T.ravel()[a], T.ravel()[b]
            cnd = 2 * Ta * Tb / (Ta + Tb)       # square cells: conductance = T
            rows += [a, b]; cols += [b, a]; vals += [cnd, cnd]
            np.add.at(diag, a, -cnd); np.add.at(diag, b, -cnd)
        L = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(n, n))
        hchd = self.h_krig.copy()
        for e, m in self._edge_masks.items():
            hchd[m] += p.chd_shift.get(e, 0.0)
        chd = self.chd.ravel()
        free = sp.diags((~chd).astype(float))
        base_rhs = np.full(n, -p.recharge * self.dft ** 2)
        for (i, j, q) in wells:
            base_rhs[idx[i, j]] -= q
        riv = [(idx[r["cells"][:, 0], r["cells"][:, 1]], r["stage"] + p.stage_shift, c_)
               for r, c_ in zip(self.rivers, p.river_cond) if len(r["cells"])]
        h = self.h_krig.ravel().copy()
        for _ in range(max_iter):
            d = diag.copy(); rhs = base_rhs.copy()
            for k, st, cnd in riv:
                conn = h[k] > st - p.bed_depth
                d[k] -= np.where(conn, cnd, 0.0)
                rhs[k] -= np.where(conn, cnd * st, cnd * p.bed_depth)
            A = free @ (L + sp.diags(d)) + sp.diags(chd.astype(float))
            rhs = np.where(chd, hchd.ravel(), rhs)
            hn = spl.spsolve(A.tocsc(), rhs)
            if np.abs(hn - h).max() < tol:
                h = hn; break
            h = hn
        H = h.reshape(nr, nc)
        sim = self.sample_obs(H)
        return Solution(head=H, params=p, sim_obs=sim, residuals=sim - self.obs_head,
                        budget=self.budget(H, T, p, riv, wells))

    def budget(self, H, T, p, riv, wells=()):
        rch = p.recharge * self.dft ** 2 * float((~self.chd).sum())
        h = H.ravel()
        rv = {}
        for r, (k, st, cnd) in zip(self.rivers, riv):
            conn = h[k] > st - p.bed_depth
            rv[r["name"]] = float(np.sum(np.where(conn, cnd * (st - h[k]), cnd * p.bed_depth)))
        edge = {}
        for e, m in self._edge_masks.items():
            q = 0.0
            ii, jj = np.nonzero(m)
            for i, j in zip(ii, jj):
                for di, dj in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                    a, b = i + di, j + dj
                    if 0 <= a < self.nr and 0 <= b < self.nc and not self.chd[a, b]:
                        cnd = 2 * T[i, j] * T[a, b] / (T[i, j] + T[a, b])
                        q += cnd * (H[i, j] - H[a, b])
            edge[e] = float(q)    # + = into model
        wq = float(sum(q for *_, q in wells))
        closure = rch + sum(rv.values()) + sum(edge.values()) + wq
        return dict(recharge=rch, rivers=rv, edges=edge, wells=wq, closure=float(closure),
                    units="ft3/d (+ into aquifer)")

    # ------------------------------------------------------------- calibration
    def labels(self):
        zl = ["K"] if self.n_zones == 1 else ["K zone 1", "K zone 2"]
        return zl + [f"{r['name']} conductance" for r in self.rivers]

    def calibrate(self, base: Params | None = None) -> CalibrationResult:
        base = base or self.default_params()
        c = self.cfg
        pri = base.vector()
        sd = np.r_[[c.k_prior_sd_ln] * self.n_zones, [c.cond_prior_sd_ln] * len(self.rivers)]
        nz = self.n_zones

        def mk(v):
            e = np.exp(v)
            return replace(base, k_zones=list(e[:nz]), river_cond=list(e[nz:]))

        def f(v):
            s = self.solve(mk(v))
            return np.r_[s.residuals / c.head_sd_ft, (v - pri) / sd]

        if c.calibrate:
            fit = least_squares(f, pri, x_scale=1.0)
            v = fit.x
            try:
                se = np.sqrt(np.diag(np.linalg.inv(fit.jac.T @ fit.jac))).tolist()
            except np.linalg.LinAlgError:
                se = [float("nan")] * len(v)
        else:
            v, se = pri, [float("nan")] * len(pri)
        sol = self.solve(mk(v))
        r = sol.residuals
        stats = dict(n_obs=int(len(r)), rmse_ft=sol.rmse, mean_error_ft=float(r.mean()),
                     mae_ft=float(np.abs(r).mean()), head_range_ft=float(np.ptp(self.obs_head)),
                     rmse_pct_range=float(sol.rmse / np.ptp(self.obs_head) * 100),
                     residuals={p.id: float(x) for p, x in zip(self.obs, r)})
        return CalibrationResult(solution=sol, std_err_ln=se, priors=pri.tolist(), labels=self.labels(), stats=stats)

    def to_dict(self):
        return dict(grid=dict(nrow=self.nr, ncol=self.nc, cell_m=self.D, bounds=[self.X0, self.X1, self.Y0, self.Y1]),
                    chd_edges=self.chd_edges, zones=self.n_zones,
                    rivers=[dict(name=r["name"], n_cells=int(len(r["cells"]))) for r in self.rivers])
