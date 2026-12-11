import { useMemo, useState } from "react";
import type { Project, Section, SectionsPayload } from "../lib/types";
import { Card, Plot, plotConfig, useWidth } from "../components/Plot";
import { C, FONT, UNIT_STYLE } from "../lib/style";

const COL_W = 110; // ft, drawn width of a well column
const M = { l: 62, r: 16, t: 34, b: 40 };

export function SectionsView({ project, data }: { project: Project; data: SectionsPayload }) {
  const [name, setName] = useState(data.sections[0]?.name ?? "");
  const sec = data.sections.find((s) => s.name === name) ?? data.sections[0];
  const [ref, width] = useWidth<HTMLDivElement>();
  if (!sec) return <Card>No section sheets in this workbook.</Card>;
  const panels = splitPanels(sec.length_ft, data.panel_ft);
  const unitsUsed = new Set<string>(sec.layers.map((l) => l.unit));
  sec.wells.forEach((w) => w.intervals.forEach((i) => unitsUsed.add(i.unit)));

  return (
    <div className="stack">
      <Card
        title={`Cross section ${sec.ends[0].split(" ")[0]}–${sec.ends[1].split(" ")[0]}`}
        right={
          <div className="row gap">
            <div className="seg">
              {data.sections.map((s) => (
                <button key={s.name} className={s.name === sec.name ? "on" : ""} onClick={() => setName(s.name)}>
                  {s.ends[0].split(" ")[0]}–{s.ends[1].split(" ")[0]} <span className="muted">({s.name})</span>
                </button>
              ))}
            </div>
            <span className="pill">Vertical exaggeration {data.ve}×</span>
          </div>
        }
      >
        <p className="muted small">
          {(sec.length_ft / 5280).toFixed(1)} miles, {sec.wells.filter((w) => !w.is_water).length} wells. Panels of{" "}
          {data.panel_ft.toLocaleString()} ft share one scale. Hover a well for its log.
        </p>
        <div ref={ref}>
          {panels.map((win, i) => (
            <Panel key={`${sec.name}-${i}`} sec={sec} win={win} ve={data.ve} panelFt={data.panel_ft} width={width}
                   first={i === 0} last={i === panels.length - 1} />
          ))}
        </div>
        <Legend units={project.units.filter((u) => unitsUsed.has(u.code))} />
        {sec.notes.length > 0 && <p className="muted small">{sec.notes.join(" · ")}</p>}
      </Card>
    </div>
  );
}

function splitPanels(L: number, P: number): [number, number][] {
  const n = Math.max(1, Math.ceil(L / P - 1e-9));
  return Array.from({ length: n }, (_, i) => [i * P, Math.min((i + 1) * P, L)] as [number, number]);
}

function Panel(props: { sec: Section; win: [number, number]; ve: number; panelFt: number; width: number; first: boolean; last: boolean }) {
  const { sec, win, ve, panelFt, width, first, last } = props;
  const fig = useMemo(() => buildPanel(sec, win, ve, panelFt, width, first, last), [sec, win, ve, panelFt, width, first, last]);
  return <Plot data={fig.data} layout={fig.layout} config={plotConfig} style={{ width: "100%" }} />;
}

function buildPanel(sec: Section, [x0, x1]: [number, number], ve: number, panelFt: number, width: number, first: boolean, last: boolean) {
  const xs = sec.xs;
  const inWin = xs.map((x) => x >= x0 && x <= x1);
  const wtIn = sec.water_table.filter(([d]) => d >= x0 && d <= x1).map(([, e]) => e);
  const tdMin = Math.min(...sec.td.filter((_, i) => inWin[i]));
  const xr: [number, number] = [x0 - 400, x0 + panelFt];
  const plotW = width - M.l - M.r;
  const pxPerFtV = (ve * plotW) / (xr[1] - xr[0]);           // vertical pixels per foot at this VE
  const headroomFt = Math.max(80, 135 / pxPerFtV);           // room for rotated well labels (~135 px)
  const lo = Math.floor((Math.min(tdMin, wtIn.length ? Math.min(...wtIn) : Infinity) - 15) / 10) * 10;
  const hi = Math.ceil((Math.max(...sec.ground.filter((_, i) => inWin[i])) + headroomFt) / 10) * 10;
  const height = Math.round(((hi - lo) * ve * plotW) / (xr[1] - xr[0])) + M.t + M.b;

  const data: Plotly.Data[] = [];
  const poly = (top: number[], bot: number[]) => ({ x: [...xs, ...[...xs].reverse()], y: [...top, ...[...bot].reverse()] });
  // inferred aquifer below well bottoms
  const below = poly(sec.td, xs.map(() => lo - 50));
  data.push({ type: "scatter", ...below, fill: "toself", mode: "none", hoverinfo: "skip", showlegend: false,
    fillcolor: "rgba(243,220,139,0.35)", fillpattern: { shape: "/", fgcolor: "rgba(0,0,0,0.12)", size: 8, solidity: 0.15 } } as Plotly.Data);
  for (const layer of sec.layers) {
    const st = UNIT_STYLE[layer.unit] ?? UNIT_STYLE.UNK;
    const bot = layer.bottom ?? sec.td;
    const p = poly(layer.top, bot);
    data.push({
      type: "scatter", ...p, fill: "toself", mode: "none", hoverinfo: "skip", showlegend: false, fillcolor: st.color,
      ...(st.pattern ? { fillpattern: { shape: st.pattern, fgcolor: "rgba(0,0,0,0.25)", bgcolor: st.color, size: 7, solidity: 0.2 } } : {}),
    } as Plotly.Data);
  }
  data.push({ type: "scatter", x: xs, y: sec.td, mode: "lines", line: { color: "#555", width: 1, dash: "dot" }, hoverinfo: "skip", showlegend: false });
  data.push({ type: "scatter", x: xs, y: sec.ground, mode: "lines", line: { color: "#3a2a1a", width: 2 }, hoverinfo: "skip", showlegend: false });
  if (sec.water_table.length)
    data.push({ type: "scatter", x: sec.water_table.map((p) => p[0]), y: sec.water_table.map((p) => p[1]), mode: "lines",
      line: { color: C.water, width: 2.4, dash: "dash" }, name: "Water table", hovertemplate: "Water table %{y:.0f} ft<extra></extra>", showlegend: false });

  const shapes: Partial<Plotly.Shape>[] = [];
  const annotations: Partial<Plotly.Annotation>[] = [];
  const hx: number[] = [], hy: number[] = [], ht: string[] = [];
  for (const w of sec.wells) {
    if (w.d_ft < x0 - 1 || w.d_ft > x1 + 1) continue;
    const x = w.d_ft;
    if (w.is_water) {
      data.push({ type: "scatter", x: [x], y: [w.ground + 6], mode: "markers", marker: { symbol: "triangle-down", size: 13, color: C.water },
        hovertemplate: `${w.id}<br>Stream point, elev. ${w.ground} ft<extra></extra>`, showlegend: false });
      annotations.push({ x, y: w.ground + 14, text: `<i>${w.id}</i>`, showarrow: false, yanchor: "bottom", font: { color: C.water, size: 11 } });
      continue;
    }
    for (const iv of w.intervals) {
      const st = UNIT_STYLE[iv.unit] ?? UNIT_STYLE.UNK;
      shapes.push({ type: "rect", x0: x - COL_W / 2, x1: x + COL_W / 2, y0: w.ground - iv.bottom, y1: w.ground - iv.top,
        fillcolor: st.color, line: { color: "black", width: 0.7 }, layer: "above" });
    }
    if (w.screen) shapes.push({ type: "rect", x0: x - COL_W * 0.9, x1: x + COL_W * 0.9, y0: w.ground - w.screen[1], y1: w.ground - w.screen[0],
      line: { color: C.screen, width: 2 }, fillcolor: "rgba(0,0,0,0)", layer: "above" });
    if (w.swl_elev != null) shapes.push({ type: "line", x0: x - COL_W * 1.7, x1: x + COL_W * 1.7, y0: w.swl_elev, y1: w.swl_elev,
      line: { color: C.water, width: 2.5 }, layer: "above" });
    annotations.push({ x, y: w.ground + 10, text: w.k ? `${w.id}  <span style="color:#5b6677">K=${w.k}</span>` : w.id,
      textangle: -90, showarrow: false, yanchor: "bottom", xanchor: "center", font: { size: 10.5 } });
    annotations.push({ x: x + COL_W, y: w.td_elev - 2, text: `TD ${(w.ground - w.td_elev).toFixed(0)}′`, showarrow: false,
      xanchor: "left", yanchor: "top", font: { size: 9, color: "#555" } });
    hx.push(x); hy.push((w.ground + w.td_elev) / 2);
    ht.push(`<b>${w.id}</b><br>Ground ${w.ground} ft` + (w.swl_elev != null ? `<br>Water level ${w.swl_elev.toFixed(1)} ft` : "") +
      (w.k ? `<br>K ${w.k} ft/d` : "") + (w.screen ? `<br>Screen ${w.screen[0]}–${w.screen[1]} ft` : w.open_end ? "<br>Open-ended" : "") +
      "<br>" + w.intervals.map((i) => `${i.top}–${i.bottom} ft: ${i.raw || i.unit}`).join("<br>"));
  }
  data.push({ type: "scatter", x: hx, y: hy, mode: "markers", marker: { size: 18, opacity: 0 }, text: ht, hovertemplate: "%{text}<extra></extra>", showlegend: false });
  const top = { yref: "paper" as const, y: 1, yanchor: "bottom" as const, showarrow: false, yshift: 4 };
  if (first) annotations.push({ ...top, x: x0, text: `<b>${sec.ends[0]}</b>`, xanchor: "left", font: { size: 15 } });
  else annotations.push({ ...top, x: x0, text: `continued from ${x0.toLocaleString()} ft`, xanchor: "left", font: { size: 11, color: C.muted } });
  if (last) annotations.push({ ...top, x: x1, text: `<b>${sec.ends[1]}</b>`, xanchor: "right", font: { size: 15 } });

  const layout: Partial<Plotly.Layout> = {
    width, height, margin: M, font: FONT, shapes, annotations, showlegend: false, hovermode: "closest",
    plot_bgcolor: "white", paper_bgcolor: "white",
    xaxis: { range: xr, title: last ? { text: "Distance along section (ft)" } : undefined, gridcolor: C.grid, zeroline: false, tickformat: ",d" },
    yaxis: { range: [lo, hi], title: { text: "Elev. (ft MSL)" }, gridcolor: C.grid, zeroline: false },
  };
  return { data, layout };
}

function Legend({ units }: { units: { code: string; name: string }[] }) {
  return (
    <div className="legend">
      {units.map((u) => (
        <span key={u.code}><i className="sw" style={{ background: UNIT_STYLE[u.code]?.color }} />{u.name}</span>
      ))}
      <span><i className="sw hatch" />Aquifer inferred below well bottoms</span>
      <span><i className="ln" style={{ borderTop: `2.5px dashed ${C.water}` }} />Water table</span>
      <span><i className="ln" style={{ borderTop: `3px solid ${C.water}`, width: 14 }} />Static water level</span>
      <span><i className="sw" style={{ border: `2px solid ${C.screen}`, background: "transparent" }} />Screened interval</span>
      <span><i className="ln" style={{ borderTop: "1.5px dotted #555" }} />Bottom of wells</span>
    </div>
  );
}
