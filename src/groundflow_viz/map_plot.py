"""Plan-view maps: location map and water-table contours."""
from __future__ import annotations
import numpy as np
from matplotlib.figure import Figure
from matplotlib.lines import Line2D

from groundflow.data import Project
from groundflow.watertable import WaterTableResult
from .style import CONTOUR, FLOW, WATER, ERAS, era_color, clean_axes

SECTION_COLORS = ["#b03a2e", "#1f5fbf", "#1a9641", "#7b3294", "#e66101"]


def figure_location_map(project: Project, sections: dict) -> Figure:
    fig = Figure(figsize=(11, 7))
    ax = fig.subplots()
    for w in project.wells.values():
        ax.plot(w.x / 1000, w.y / 1000, "o" if w.kind == "well" else "v", color="#888" if w.kind == "well" else WATER, ms=4)
        ax.text(w.x / 1000, w.y / 1000 + 0.15, w.id, fontsize=6.5, ha="center", color="#333")
    for i, s in enumerate(sections.values()):
        c = SECTION_COLORS[i % len(SECTION_COLORS)]
        pts = [project.wells[w.id] if w.id in project.wells else None for w in s.wells]
        logs = {lw.id: lw for lw in project.sections[s.name]}
        xs = [logs[w.id].x / 1000 for w in s.wells]; ys = [logs[w.id].y / 1000 for w in s.wells]
        ax.plot(xs, ys, "-", color=c, lw=1.8)
        ax.text(xs[0], ys[0], s.ends[0].split()[0] + "  ", ha="right", va="center", fontweight="bold", color=c, fontsize=12)
        ax.text(xs[-1], ys[-1], "  " + s.ends[1].split()[0], ha="left", va="center", fontweight="bold", color=c, fontsize=12)
    ax.set_aspect("equal"); ax.set_xlabel("UTM Easting (km)"); ax.set_ylabel("UTM Northing (km)")
    ax.set_title(f"{project.name} — wells and section lines", loc="left", fontweight="bold")
    ax.grid(color="#00000012"); clean_axes(ax)
    fig.tight_layout()
    return fig


def draw_water_table(ax, wt: WaterTableResult, interval=10.0, arrows=True, labels=True, fill=True):
    E = wt.gx / 1000; N = wt.gy / 1000
    Z = np.ma.masked_where(~wt.inside, wt.z)
    zmin, zmax = np.floor(Z.min() / interval) * interval, np.ceil(Z.max() / interval) * interval
    lv = np.arange(zmin, zmax + interval, interval)
    if fill:
        ax.contourf(E, N, Z, levels=lv, cmap="Blues_r", alpha=0.55)
    cs = ax.contour(E, N, Z, levels=lv, colors=CONTOUR,
                    linewidths=[1.6 if l % (5 * interval) == 0 else 0.8 for l in lv])
    ax.clabel(cs, fmt="%d", fontsize=8.5, inline_spacing=4)
    if arrows:
        dzdy, dzdx = np.gradient(wt.z, wt.gy, wt.gx)
        step = max(1, int(len(wt.gx) / 9))
        span = (E.max() - E.min()) / 40
        for i in range(step // 2, len(wt.gy), step):
            for j in range(step // 2, len(wt.gx), step):
                if wt.inside[i, j]:
                    u, v = -dzdx[i, j], -dzdy[i, j]; n = np.hypot(u, v)
                    if n > 0:
                        ax.annotate("", xy=(E[j] + u / n * span, N[i] + v / n * span), xytext=(E[j], N[i]),
                                    arrowprops=dict(arrowstyle="-|>", color=FLOW, lw=1.3, mutation_scale=11))
    seen_era = {}
    for p in wt.points:
        if p.kind == "stream":
            ax.scatter(p.x / 1000, p.y / 1000, marker="v", s=110, facecolors="white", edgecolors=WATER, lw=1.8, zorder=6)
        elif not p.used:
            ax.scatter(p.x / 1000, p.y / 1000, s=46, facecolors="white", edgecolors="#7b3294", lw=1.8, zorder=6)
        else:
            c, lab = era_color(p.year)
            ax.scatter(p.x / 1000, p.y / 1000, s=46, c=c, edgecolors="k", lw=0.6, zorder=6)
            seen_era[lab] = c
    texts = []
    if labels:
        for p in wt.points:
            lab = f"{p.id} {p.head:.0f}" + (f" ({p.residual:+.0f})" if p.flagged else "")
            texts.append(ax.text(p.x / 1000 + 0.12, p.y / 1000 + 0.08, lab, fontsize=7.3,
                                 color="#b30000" if p.flagged else "#222", fontweight="bold" if p.flagged else "normal",
                                 zorder=8, bbox=dict(fc="white", ec="none", alpha=0.6, pad=0.5)))
        try:
            from adjustText import adjust_text
            adjust_text(texts, x=[p.x / 1000 for p in wt.points], y=[p.y / 1000 for p in wt.points], ax=ax,
                        arrowprops=dict(arrowstyle="-", color="#666", lw=0.5), expand=(1.3, 1.5))
        except Exception:
            pass
    ax.set_aspect("equal"); ax.set_xlabel("UTM Easting (km)"); ax.set_ylabel("UTM Northing (km)")
    ax.set_xlim(E[0], E[-1]); ax.set_ylim(N[0], N[-1]); ax.grid(color="#00000012")
    handles = [Line2D([], [], marker="o", lw=0, mfc=c, mec="k", ms=7, label=f"Well, WL measured {lab}")
               for lab, c in sorted(seen_era.items(), key=lambda kv: [e[3] for e in ERAS].index(kv[0]) if kv[0] in [e[3] for e in ERAS] else 99)]
    handles += [Line2D([], [], marker="v", lw=0, mfc="white", mec=WATER, ms=9, label="Stream point (not contoured)"),
                Line2D([], [], marker="o", lw=0, mfc="white", mec="#7b3294", ms=7, label="Excluded from contouring"),
                Line2D([], [], color=CONTOUR, lw=1, label=f"Water-table contour, ft MSL ({interval:g}-ft interval)"),
                Line2D([], [], marker=r"$\rightarrow$", color=FLOW, lw=0, ms=14, label="Inferred flow direction")]
    return handles


def figure_water_table(project: Project, wt: WaterTableResult, interval=10.0) -> Figure:
    fig = Figure(figsize=(16, 10.5))
    ax = fig.subplots()
    handles = draw_water_table(ax, wt, interval=interval)
    ax.legend(handles=handles, loc="upper left", fontsize=8.5, framealpha=0.92)
    used = [p for p in wt.points if p.used]
    note = (f"Kriging: universal (linear drift), {len(used)} wells.  "
            f"Regional gradient ≈ {wt.gradient_ft_per_ft * 1000:.1f} ft/1,000 ft toward {wt.flow_azimuth_deg:.0f}°.  "
            f"Leave-one-out RMSE = {wt.loo_rmse:.1f} ft.\n"
            "Red labels: interior wells whose head differs from the value kriged without them by more than the "
            "outlier threshold (difference in parentheses, ft).  " + " ".join(wt.notes))
    ax.text(1.0, -0.10, note, transform=ax.transAxes, ha="right", va="top", fontsize=8,
            bbox=dict(fc="white", ec="#999", alpha=0.92))
    ax.set_title(f"{project.name} — water-table contour map", loc="left", fontsize=14, fontweight="bold")
    fig.tight_layout()
    return fig
