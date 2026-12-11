"""Cross-section rendering (fixed vertical exaggeration, stacked panels)."""
from __future__ import annotations
import numpy as np
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle, Patch
from matplotlib.lines import Line2D

from groundflow import lithology
from groundflow.sections import Section
from .style import UNIT_STYLE, WATER, SCREEN, clean_axes


def legend_handles(section: Section | None = None):
    used = set()
    if section is not None:
        for w in section.wells:
            used |= {iv.unit for iv in w.intervals}
        used |= {u for u, *_ in section.layers}
    units = [u for u in lithology.UNITS if (section is None or u in used)]
    h = [Patch(facecolor=UNIT_STYLE[u]["color"], hatch=UNIT_STYLE[u]["hatch"], edgecolor="#555",
               label=lithology.UNITS[u]) for u in units]
    h += [Patch(facecolor=UNIT_STYLE["OUT"]["color"], alpha=0.35, hatch="////", edgecolor="#999",
                label="Aquifer inferred below well bottoms (base not penetrated)"),
          Line2D([], [], color=WATER, lw=2, ls="--", label="Water table (static water levels)"),
          Line2D([], [], marker="v", color=WATER, lw=0, ms=9, label="Stream point"),
          Patch(fill=False, edgecolor=SCREEN, lw=1.4, label="Screened / perforated interval"),
          Line2D([], [], marker="^", color=SCREEN, lw=0, ms=6, label="Open-ended casing"),
          Line2D([], [], color="#555", ls=":", label="Bottom of wells")]
    return h


def draw_panel(ax, s: Section, window, ve=10.0, panel_ft=None, label_ends=(True, True), col_w=110.0):
    x0, x1 = window
    panel_ft = panel_ft or (x1 - x0)
    xs = s.xs
    for u, top, bot in s.layers:
        st = UNIT_STYLE[u]
        if bot is None:
            ax.fill_between(xs, s.td_surface, top, facecolor=st["color"], lw=0)
        else:
            ax.fill_between(xs, bot, top, where=(top - bot) > 0.05, facecolor=st["color"], hatch=st["hatch"],
                            edgecolor="#00000040", lw=0)
    m = (xs >= x0) & (xs <= x1)
    wt_in = [e for d, e in s.water_table if x0 <= d <= x1]
    lo = np.floor((min(s.td_surface[m].min(), min(wt_in) if wt_in else 1e9) - 15) / 10) * 10
    hi = np.ceil((s.ground[m].max() + 80) / 10) * 10
    ax.fill_between(xs, lo - 50, s.td_surface, facecolor=UNIT_STYLE["OUT"]["color"], alpha=0.35, lw=0,
                    hatch="////", edgecolor="#00000018")
    ax.plot(xs, s.td_surface, color="#555", lw=0.8, ls=":")
    ax.plot(xs, s.ground, color="#3a2a1a", lw=1.6)
    if s.water_table:
        wx, wy = zip(*s.water_table)
        ax.plot(wx, wy, color=WATER, lw=2, ls="--", zorder=5)
    for w in s.wells:
        x = w.d_ft
        if not (x0 - 1 <= x <= x1 + 1):
            continue
        if w.is_water:
            ax.plot(x, w.ground + 6, marker="v", ms=11, color=WATER, zorder=7)
            ax.text(x, w.ground + 14, w.id, ha="center", va="bottom", fontsize=8, color=WATER, style="italic")
            continue
        for iv in w.intervals:
            st = UNIT_STYLE.get(iv.unit, UNIT_STYLE["UNK"])
            ax.add_patch(Rectangle((x - col_w / 2, w.ground - iv.bottom), col_w, iv.bottom - iv.top,
                                   facecolor=st["color"], hatch=st["hatch"], edgecolor="k", lw=0.6, zorder=6))
        if w.screen:
            a, b = w.screen
            ax.add_patch(Rectangle((x - col_w * 0.9, w.ground - b), col_w * 1.8, b - a, fill=False,
                                   edgecolor=SCREEN, lw=1.4, zorder=8))
        elif w.open_end:
            ax.plot(x, w.td_elev, marker="^", color=SCREEN, ms=5, zorder=8)
        if w.swl_elev is not None:
            ax.plot([x - col_w * 1.6, x + col_w * 1.6], [w.swl_elev] * 2, color=WATER, lw=2, zorder=9)
        ax.plot([x, x], [w.ground, w.ground + 8], color="k", lw=0.8)
        lab = w.id + (f"\nK={w.k:g} ft/d" if w.k else "")
        ax.text(x, w.ground + 10, lab, rotation=90, ha="center", va="bottom", fontsize=7.5)
        ax.text(x + col_w * 0.8, w.td_elev - 3, f"TD {w.intervals[-1].bottom:g}'", fontsize=6.5, ha="left",
                va="top", color="#444")
    ax.set_xlim(x0 - 400, x0 + panel_ft)
    ax.set_ylim(lo, hi)
    ax.set_aspect(ve)
    ax.set_ylabel("Elev. (ft MSL)", fontsize=9)
    ax.tick_params(labelsize=8)
    ax.grid(color="#00000014", lw=0.6)
    clean_axes(ax)
    ax.spines["bottom"].set_bounds(x0, x1)
    ax.set_xticks([t for t in ax.get_xticks() if x0 <= t <= x1])
    if label_ends[0]:
        ax.text(x0, hi, s.ends[0], fontsize=13, fontweight="bold", ha="left", va="bottom")
    if label_ends[1]:
        ax.text(x1, hi, s.ends[1], fontsize=13, fontweight="bold", ha="center", va="bottom")


def figure_section(s: Section, ve=10.0, panel_ft=16500.0, title=None, width_in=17.0) -> Figure:
    wins = s.panels(panel_ft)
    n = len(wins)
    fig = Figure(figsize=(width_in, 2.9 * n + 2.2))
    axs = fig.subplots(n, 1, squeeze=False)[:, 0]
    for i, (ax, wn) in enumerate(zip(axs, wins)):
        draw_panel(ax, s, wn, ve=ve, panel_ft=panel_ft, label_ends=(i == 0, i == n - 1))
        if i > 0:
            ax.text(wn[0], ax.get_ylim()[1], f"(continued from {wn[0]:,.0f} ft)", fontsize=9, ha="left", va="bottom", color="#555")
    axs[-1].set_xlabel("Distance along section (ft)")
    fig.suptitle((title or f"Cross section {s.ends[0].split()[0]}–{s.ends[1].split()[0]}") +
                 f"   —   vertical exaggeration {ve:g}× (all panels at the same scale)",
                 x=0.05, ha="left", fontsize=13, fontweight="bold")
    fig.legend(handles=legend_handles(s), loc="lower center", ncol=4, fontsize=8.5, frameon=False,
               bbox_to_anchor=(0.5, 0.005))
    fig.tight_layout(rect=(0, 0.09, 1, 0.97))
    return fig
