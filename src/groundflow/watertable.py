"""Water-table surface by universal kriging with leave-one-out cross-validation."""
from __future__ import annotations
from dataclasses import dataclass, field
import numpy as np
from scipy.spatial import ConvexHull
from pykrige.uk import UniversalKriging
from pykrige.ok import OrdinaryKriging

from .data import Project, FT_PER_M
from .config import WaterTableOptions


@dataclass
class PointResult:
    id: str
    x: float
    y: float
    head: float
    year: int | None
    kind: str
    used: bool
    reason: str = ""
    residual: float = 0.0       # observed - kriged without this point
    flagged: bool = False
    on_hull: bool = False


@dataclass
class WaterTableResult:
    points: list
    gx: np.ndarray        # grid x (m)
    gy: np.ndarray        # grid y (m)
    z: np.ndarray         # heads, ft
    variance: np.ndarray
    inside: np.ndarray    # bool mask: within buffered data hull
    gradient_ft_per_ft: float
    flow_azimuth_deg: float
    loo_rmse: float
    variogram_params: list
    notes: list = field(default_factory=list)

    def sample(self, x, y):
        """Bilinear sample of the (unmasked) surface at UTM m."""
        from scipy.interpolate import RegularGridInterpolator
        f = RegularGridInterpolator((self.gy, self.gx), self.z, bounds_error=False, fill_value=None)
        return f(np.column_stack([np.atleast_1d(y), np.atleast_1d(x)]))

    def summary(self):
        used = [p for p in self.points if p.used]
        return dict(n_used=len(used), loo_rmse_ft=self.loo_rmse, gradient_ft_per_1000ft=self.gradient_ft_per_ft * 1000,
                    flow_azimuth_deg=self.flow_azimuth_deg,
                    flagged=[dict(id=p.id, residual=p.residual) for p in self.points if p.flagged],
                    excluded=[dict(id=p.id, reason=p.reason, residual=p.residual) for p in self.points if not p.used],
                    notes=self.notes)


def merge_coincident(x, y, v, tol=5.0):
    """Average values of points closer than `tol` (same units as x/y).

    Kriging systems are singular when two control points share a location
    (e.g. a nested well pair like W06 T1/T2). Some LAPACK builds (notably on
    Windows) detect this exactly and raise, so duplicates are merged first.
    """
    x = np.asarray(x, float); y = np.asarray(y, float); v = np.asarray(v, float)
    used = np.zeros(len(x), bool)
    ox, oy, ov = [], [], []
    for i in range(len(x)):
        if used[i]:
            continue
        near = (~used) & (np.hypot(x - x[i], y - y[i]) < tol)
        used |= near
        ox.append(x[near].mean()); oy.append(y[near].mean()); ov.append(v[near].mean())
    return np.array(ox), np.array(oy), np.array(ov)


def points_in_polygon(pts, poly):
    """Vectorized ray-casting point-in-polygon test."""
    x, y = pts[:, 0], pts[:, 1]
    inside = np.zeros(len(pts), bool)
    px, py = poly[:, 0], poly[:, 1]
    j = len(poly) - 1
    for i in range(len(poly)):
        cond = ((py[i] > y) != (py[j] > y)) & (x < (px[j] - px[i]) * (y - py[i]) / (py[j] - py[i] + 1e-300) + px[i])
        inside ^= cond
        j = i
    return inside


def _kriger(x, y, h, opt):
    if opt.drift:
        return UniversalKriging(x, y, h, variogram_model=opt.variogram, drift_terms=["regional_linear"], nlags=8)
    return OrdinaryKriging(x, y, h, variogram_model=opt.variogram, nlags=8)


def krige_water_table(project: Project, opt: WaterTableOptions | None = None) -> WaterTableResult:
    opt = opt or WaterTableOptions()
    pts, seen = [], []
    for w in project.wells.values():
        if w.head is None:
            continue
        reason = ""
        if w.id in opt.exclude:
            reason = "excluded by user"
        elif w.kind == "stream" and not opt.use_stream_points:
            reason = "stream point (ground elevation, not measured stage)"
        else:
            for s in seen:
                if np.hypot(w.x - s.x, w.y - s.y) < 5:
                    reason = f"same location as {s.id}"
                    break
        pr = PointResult(w.id, w.x, w.y, w.head, w.water_level_year, w.kind, used=(reason == ""), reason=reason)
        if pr.used:
            seen.append(pr)
        if reason.startswith("same location"):
            continue   # true duplicate: drop silently from display (reported by validation)
        pts.append(pr)
    used = [p for p in pts if p.used]
    if len(used) < 5:
        raise ValueError("At least 5 water-level points are needed to contour the water table.")
    X = np.array([p.x for p in used]); Y = np.array([p.y for p in used]); H = np.array([p.head for p in used])
    x0, y0 = X.mean(), Y.mean()
    xs, ys = (X - x0) / 1000, (Y - y0) / 1000

    # regional plane
    A = np.c_[xs, ys, np.ones_like(xs)]
    c, *_ = np.linalg.lstsq(A, H, rcond=None)
    grad = np.hypot(c[0], c[1]) / (1000 * FT_PER_M)   # ft/ft
    az = float((np.degrees(np.arctan2(-c[0], -c[1])) + 360) % 360)

    # leave-one-out
    for i, p in enumerate(used):
        m = np.arange(len(H)) != i
        z, _ = _kriger(xs[m], ys[m], H[m], opt).execute("points", xs[i:i + 1], ys[i:i + 1])
        p.residual = float(H[i] - np.asarray(z)[0])
    uk = _kriger(xs, ys, H, opt)
    for p in pts:
        if not p.used:
            z, _ = uk.execute("points", np.array([(p.x - x0) / 1000]), np.array([(p.y - y0) / 1000]))
            p.residual = float(p.head - np.asarray(z)[0])
    hull = ConvexHull(np.c_[xs, ys])
    hull_ids = {used[i].id for i in hull.vertices}
    for p in pts:
        p.on_hull = p.id in hull_ids
        p.flagged = p.used and (not p.on_hull) and abs(p.residual) > opt.outlier_ft
    loo = float(np.sqrt(np.mean([p.residual ** 2 for p in used])))

    # grid
    pad = opt.buffer_km + 0.5
    allx = np.array([p.x for p in pts]); ally = np.array([p.y for p in pts])
    gx = np.arange(allx.min() - pad * 1000, allx.max() + pad * 1000 + 1, opt.cell_m)
    gy = np.arange(ally.min() - pad * 1000, ally.max() + pad * 1000 + 1, opt.cell_m)
    z, ss = uk.execute("grid", (gx - x0) / 1000, (gy - y0) / 1000)
    hp = np.c_[xs, ys][hull.vertices]
    cen = hp.mean(0)
    hb = cen + (hp - cen) * (1 + opt.buffer_km / np.linalg.norm(hp - cen, axis=1))[:, None]
    GX, GY = np.meshgrid((gx - x0) / 1000, (gy - y0) / 1000)
    inside = points_in_polygon(np.c_[GX.ravel(), GY.ravel()], hb).reshape(GX.shape)

    notes = []
    # outlier suggestion: departure from a robust (iteratively trimmed) regional plane
    keep = np.ones(len(H), bool)
    for _ in range(3):
        cc, *_ = np.linalg.lstsq(A[keep], H[keep], rcond=None)
        dev = H - A @ cc
        mad = 1.4826 * np.median(np.abs(dev[keep] - np.median(dev[keep])))
        keep = np.abs(dev) <= max(3 * mad, 2 * opt.outlier_ft)
    suspects = [(p, d) for p, d, k in zip(used, dev, keep) if not k]
    if suspects:
        notes.append("Review these wells (far from regional trend; exclude if not representative): " +
                     ", ".join(f"{p.id} ({d:+.0f} ft)" for p, d in sorted(suspects, key=lambda t: -abs(t[1]))))
    yrs = [p.year for p in used if p.year]
    if yrs and max(yrs) - min(yrs) > 5:
        notes.append(f"Composite surface: water levels measured {min(yrs)}-{max(yrs)}.")
    return WaterTableResult(points=pts, gx=gx, gy=gy, z=np.asarray(z), variance=np.asarray(ss), inside=inside,
                            gradient_ft_per_ft=float(grad), flow_azimuth_deg=az, loo_rmse=loo,
                            variogram_params=[float(v) for v in uk.variogram_model_parameters], notes=notes)
