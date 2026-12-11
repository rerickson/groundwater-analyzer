"""Flow-model and sensitivity figures."""
from __future__ import annotations
import numpy as np
from matplotlib.figure import Figure
from matplotlib.lines import Line2D

from groundflow.flowmodel import FlowModel, CalibrationResult, FT3D_TO_AFY, FT3D_TO_CFS
from groundflow.sensitivity import SensitivityResult
from .style import CONTOUR, FLOW, WATER, POS, NEG, clean_axes


def draw_heads(ax, model: FlowModel, cal: CalibrationResult, interval=10.0):
    sol = cal.solution
    E, N = model.XC / 1000, model.YC / 1000
    h = sol.head
    lv = np.arange(np.floor(h.min() / interval) * interval, np.ceil(h.max() / interval) * interval + interval, interval)
    ax.contourf(E, N, h, levels=lv, cmap="Blues_r", alpha=0.5)
    cs = ax.contour(E, N, h, levels=lv, colors=CONTOUR, linewidths=[1.6 if l % (5 * interval) == 0 else 0.8 for l in lv])
    ax.clabel(cs, fmt="%d", fontsize=8.5)
    ax.contour(E, N, model.h_krig, levels=lv, colors="#888", linewidths=0.7, linestyles="--")
    dhy, dhx = np.gradient(h, -model.D, model.D)
    st = max(2, model.nc // 16)
    for i in range(st // 2, model.nr, st):
        for j in range(st // 2, model.nc - 1, st):
            u, v = -dhx[i, j], -dhy[i, j]; n = np.hypot(u, v)
            if n > 0:
                ax.annotate("", xy=(E[i, j] + u / n * 0.5, N[i, j] + v / n * 0.5), xytext=(E[i, j], N[i, j]),
                            arrowprops=dict(arrowstyle="-|>", color=FLOW, lw=1.1, mutation_scale=10))
    for r in model.rivers:
        if len(r["cells"]):
            ax.plot(model.xc[r["cells"][:, 1]] / 1000, model.yc[r["cells"][:, 0]] / 1000, "s", ms=4.2, color="#1f8fd6", mec="none")
    if model.cfg.k_split:
        v = model.cfg.k_split["value"] / 1000
        (ax.axvline if model.cfg.k_split.get("axis", "x") == "x" else ax.axhline)(v, color="#7b3294", ls=":", lw=1.2)
    for e, m in model._edge_masks.items():
        ii, jj = np.nonzero(m)
        ax.plot(model.xc[jj] / 1000, model.yc[ii] / 1000, "s", ms=3, color="k", alpha=0.25, mec="none")
    for o, r in zip(model.obs, sol.residuals):
        ax.scatter(o.x / 1000, o.y / 1000, s=12 + abs(r) * 9, c=POS if r > 0 else NEG, edgecolors="k", lw=0.5, zorder=6, alpha=0.85)
        ax.text(o.x / 1000 + 0.1, o.y / 1000 + 0.08, f"{o.id} {r:+.0f}", fontsize=6.8, zorder=7)
    ax.set_aspect("equal"); ax.set_xlabel("UTM Easting (km)"); ax.set_ylabel("UTM Northing (km)")
    return [Line2D([], [], color=CONTOUR, lw=1, label="Simulated water table, ft MSL"),
            Line2D([], [], color="#888", lw=0.8, ls="--", label="Kriged (observed) water table"),
            Line2D([], [], marker="o", lw=0, mfc=POS, mec="k", ms=8, label="Simulated > observed (size ∝ |residual|)"),
            Line2D([], [], marker="o", lw=0, mfc=NEG, mec="k", ms=8, label="Simulated < observed"),
            Line2D([], [], marker="s", lw=0, color="#1f8fd6", ms=6, label="River cells"),
            Line2D([], [], marker="s", lw=0, color="k", alpha=0.3, ms=6, label="Specified-head boundary"),
            Line2D([], [], marker=r"$\rightarrow$", lw=0, color=FLOW, ms=13, label="Simulated flow direction")]


def summary_text(model: FlowModel, cal: CalibrationResult) -> str:
    st, sol = cal.stats, cal.solution
    p, b = sol.params, sol.budget
    lines = [f"CALIBRATION ({st['n_obs']} wells)",
             f"  RMSE {st['rmse_ft']:.1f} ft   mean error {st['mean_error_ft']:+.1f} ft",
             f"  RMSE / head range = {st['rmse_pct_range']:.1f} %", "", "PARAMETERS"]
    for lab, v, pr in zip(cal.labels, np.exp(p.vector()), np.exp(cal.priors)):
        unit = "ft/d" if lab.startswith("K") else "ft²/d/cell"
        lines.append(f"  {lab}: {v:,.0f} {unit} (prior {pr:,.0f})")
    lines += [f"  Recharge {p.recharge * 12 * 365.25:.1f} in/yr   thickness {p.thickness:g} ft", "",
              "WATER BUDGET (acre-ft/yr, + in)", f"  Recharge      {b['recharge'] * FT3D_TO_AFY:>10,.0f}"]
    for k, v in b["edges"].items():
        lines.append(f"  {k} edge        {v * FT3D_TO_AFY:>10,.0f}")
    for k, v in b["rivers"].items():
        lines.append(f"  {k[:12]:12s}  {v * FT3D_TO_AFY:>10,.0f}  ({-v * FT3D_TO_CFS:,.0f} cfs gain)")
    lines.append(f"  Closure error {abs(b['closure']):.2g} ft³/d")
    return "\n".join(lines)


def figure_model(model: FlowModel, cal: CalibrationResult, title="Calibrated 2D steady-state flow model") -> Figure:
    fig = Figure(figsize=(17, 13))
    gsp = fig.add_gridspec(2, 3, height_ratios=[1.45, 1], hspace=0.28, wspace=0.28)
    ax = fig.add_subplot(gsp[0, :])
    handles = draw_heads(ax, model, cal)
    ax.legend(handles=handles, loc="upper left", fontsize=8.3, framealpha=0.92)
    ax.set_title(title + ": simulated heads and residuals", loc="left", fontsize=13.5, fontweight="bold")
    sol = cal.solution
    a2 = fig.add_subplot(gsp[1, 0])
    ob, sm = model.obs_head, sol.sim_obs
    lim = [np.floor(min(ob.min(), sm.min()) / 10) * 10 - 10, np.ceil(max(ob.max(), sm.max()) / 10) * 10 + 10]
    a2.scatter(ob, sm, s=30, c=CONTOUR); a2.plot(lim, lim, "k-", lw=0.8)
    sd = model.cfg.head_sd_ft
    a2.fill_between(lim, [l - sd for l in lim], [l + sd for l in lim], color="#00000010")
    a2.set_xlim(lim); a2.set_ylim(lim); a2.set_aspect("equal")
    a2.set_xlabel("Observed head (ft MSL)"); a2.set_ylabel("Simulated head (ft MSL)")
    a2.set_title(f"Simulated vs observed (band = ±{sd:g} ft)", loc="left", fontsize=10.5, fontweight="bold")
    for o, s_, r in zip(model.obs, sm, sol.residuals):
        if abs(r) > 15:
            a2.annotate(o.id, (o.head, s_), xytext=(4, -3), textcoords="offset points", fontsize=7)
    a3 = fig.add_subplot(gsp[1, 1])
    r = sol.residuals
    a3.hist(r, bins=np.arange(np.floor(r.min() / 5) * 5, np.ceil(r.max() / 5) * 5 + 5, 5), color=CONTOUR, edgecolor="white")
    a3.axvline(0, color="k", lw=0.8)
    a3.set_xlabel("Residual, simulated − observed (ft)"); a3.set_ylabel("Wells")
    a3.set_title("Residuals", loc="left", fontsize=10.5, fontweight="bold")
    clean_axes(a2); clean_axes(a3)
    a4 = fig.add_subplot(gsp[1, 2]); a4.axis("off")
    a4.text(0, 1, summary_text(model, cal), va="top", family="monospace", fontsize=9.2)
    return fig


def figure_sensitivity(sr: SensitivityResult, title="Sensitivity analysis") -> Figure:
    rows = sorted(sr.rows, key=lambda r: max(r["mean_dh"]))
    fig = Figure(figsize=(18, 6.8))
    axs = fig.subplots(1, 3, gridspec_kw=dict(width_ratios=[1.25, 1, 0.85], wspace=0.55))
    ax = axs[0]; y = np.arange(len(rows))
    ax.barh(y, [-r["mean_dh"][0] for r in rows], color=NEG, height=0.62, label="Low value")
    ax.barh(y, [r["mean_dh"][1] for r in rows], color=POS, height=0.62, label="High value")
    for i, r in enumerate(rows):
        ax.text(-r["mean_dh"][0] - 0.3, i, r["low"], ha="right", va="center", fontsize=8)
        ax.text(r["mean_dh"][1] + 0.3, i, r["high"], ha="left", va="center", fontsize=8)
    ax.set_yticks(y, [r["parameter"] for r in rows], fontsize=9); ax.axvline(0, color="k", lw=0.8)
    m = max(max(r["mean_dh"]) for r in rows) * 1.35 + 0.5
    ax.set_xlim(-m, m)
    ax.set_xticks(ax.get_xticks(), [f"{abs(t):g}" for t in ax.get_xticks()]); ax.set_xlim(-m, m)
    ax.set_xlabel("Mean absolute change in simulated head at wells (ft)")
    ax.set_title("Head sensitivity (one parameter at a time)", loc="left", fontweight="bold")
    ax.legend(loc="lower right", fontsize=8, frameon=False)
    ax = axs[1]
    for i, r in enumerate(rows):
        ax.plot(r["rmse"], [i, i], color="#999", lw=1)
        ax.plot(r["rmse"][0], i, "o", color=NEG); ax.plot(r["rmse"][1], i, "o", color=POS)
    ax.axvline(sr.base["rmse"], color="k", ls="--", lw=0.8)
    ax.text(1.0, 1.0, f"dashed = calibrated {sr.base['rmse']:.1f} ft", transform=ax.transAxes, ha="right", va="bottom", fontsize=8)
    ax.set_yticks(y, [""] * len(y)); ax.set_xlabel("RMSE vs observed heads (ft)")
    ax.set_title("Effect on calibration fit", loc="left", fontweight="bold")
    ax = axs[2]
    cs = sorted(sr.css.items(), key=lambda kv: kv[1])
    ax.barh([k for k, _ in cs], [v for _, v in cs], color=CONTOUR, height=0.6)
    for i, (k, v) in enumerate(cs):
        ax.text(v, i, f" {v:.2f}", va="center", fontsize=8.5)
    ax.set_xlabel("Composite scaled sensitivity (–)")
    ax.set_title("Information in head data\nper parameter (CSS)", loc="left", fontweight="bold")
    for a in axs:
        clean_axes(a)
    fig.suptitle(title, x=0.06, ha="left", fontsize=14, fontweight="bold", y=1.0)
    if sr.notes:
        fig.subplots_adjust(bottom=0.12 + 0.045 * len(sr.notes))
        fig.text(0.06, 0.02, "\n".join("• " + n for n in sr.notes), fontsize=9, va="bottom")
    return fig
