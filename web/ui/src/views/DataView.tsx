import { useMemo, useState } from "react";
import type { Project, WellRow } from "../lib/types";
import { Card, Plot, plotConfig } from "../components/Plot";
import { C, FONT, fmt } from "../lib/style";

const SECTION_COLORS = ["#b03a2e", "#1f5fbf", "#1a9641", "#7b3294"];

export function DataView({ project }: { project: Project }) {
  const s = project.summary;
  const counts = useMemo(() => {
    const c = { error: 0, warning: 0, info: 0 };
    project.issues.forEach((i) => (c[i.severity] += 1));
    return c;
  }, [project.issues]);

  return (
    <div className="stack">
      <div className="tiles">
        <Tile label="Wells" value={s.wells} />
        <Tile label="With water level" value={s.with_water_level} />
        <Tile label="With pumping-test K" value={s.with_k} />
        <Tile label="Stream points" value={s.stream_points} />
        <Tile label="Section lines" value={Object.keys(s.sections).length} />
        <Tile label="Data warnings" value={counts.warning} tone={counts.warning ? "warn" : undefined} />
      </div>
      <div className="grid-2">
        <Card title="Wells and section lines">
          <LocationMap project={project} />
        </Card>
        <Card title="Data checks" right={<span className="muted">{counts.error} errors · {counts.warning} warnings · {counts.info} info</span>}>
          <div className="table-wrap" style={{ maxHeight: 520 }}>
            <table className="tbl">
              <thead><tr><th>Severity</th><th>Where</th><th>Message</th></tr></thead>
              <tbody>
                {project.issues.map((i, n) => (
                  <tr key={n} className={`sev-${i.severity}`}>
                    <td><span className={`badge ${i.severity}`}>{i.severity}</span></td>
                    <td className="nowrap">{i.where}</td>
                    <td>{i.message}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
      <Card title="Wells">
        <WellsTable wells={project.wells} />
      </Card>
    </div>
  );
}

function Tile(props: { label: string; value: number | string; tone?: "warn" }) {
  return (
    <div className={`tile ${props.tone ?? ""}`}>
      <div className="tile-v">{props.value}</div>
      <div className="tile-l">{props.label}</div>
    </div>
  );
}

function LocationMap({ project }: { project: Project }) {
  const wells = project.wells.filter((w) => w.kind === "well");
  const streams = project.wells.filter((w) => w.kind === "stream");
  const traces: Plotly.Data[] = [
    {
      type: "scatter", mode: "text+markers", name: "Wells",
      x: wells.map((w) => w.x / 1000), y: wells.map((w) => w.y / 1000),
      text: wells.map((w) => w.id), textposition: "top center", textfont: { size: 9, color: C.muted },
      marker: { size: 7, color: "#6b7787", line: { color: "white", width: 1 } },
      hovertemplate: "%{text}<extra></extra>",
    },
    {
      type: "scatter", mode: "markers", name: "Stream points",
      x: streams.map((w) => w.x / 1000), y: streams.map((w) => w.y / 1000), text: streams.map((w) => w.id),
      marker: { size: 11, symbol: "triangle-down", color: C.water }, hovertemplate: "%{text}<extra></extra>",
    },
  ];
  const annotations: Partial<Plotly.Annotation>[] = [];
  Object.entries(project.section_lines).forEach(([name, pts], i) => {
    const color = SECTION_COLORS[i % SECTION_COLORS.length];
    // order along principal direction, matching the core's section ordering
    const ex = Math.abs(pts[pts.length - 1].x - pts[0].x) >= Math.abs(pts[pts.length - 1].y - pts[0].y);
    const sorted = [...pts].sort((a, b) => (ex ? a.x - b.x : a.y - b.y));
    traces.push({
      type: "scatter", mode: "lines", name: `Section ${name}`, x: sorted.map((p) => p.x / 1000), y: sorted.map((p) => p.y / 1000),
      line: { color, width: 2.5 }, hoverinfo: "skip",
    });
    const letter = "ABCDEFGH"[i];
    annotations.push({ x: sorted[0].x / 1000, y: sorted[0].y / 1000, text: `<b>${letter}</b>`, showarrow: false, xshift: -14, font: { color, size: 15 } });
    annotations.push({ x: sorted[sorted.length - 1].x / 1000, y: sorted[sorted.length - 1].y / 1000, text: `<b>${letter}′</b>`, showarrow: false, xshift: 14, font: { color, size: 15 } });
  });
  return (
    <Plot
      data={traces}
      layout={{
        autosize: true, height: 520, margin: { l: 55, r: 10, t: 10, b: 45 }, font: FONT, annotations,
        xaxis: { title: { text: "UTM Easting (km)" }, gridcolor: C.grid, zeroline: false },
        yaxis: { title: { text: "UTM Northing (km)" }, gridcolor: C.grid, zeroline: false, scaleanchor: "x", scaleratio: 1 },
        legend: { orientation: "h", y: -0.15 }, plot_bgcolor: "white", paper_bgcolor: "white", showlegend: true,
      }}
      config={plotConfig} style={{ width: "100%" }} useResizeHandler
    />
  );
}

type SortKey = keyof WellRow;
function WellsTable({ wells }: { wells: WellRow[] }) {
  const [sort, setSort] = useState<{ key: SortKey; asc: boolean }>({ key: "id", asc: true });
  const cols: [SortKey, string, (w: WellRow) => string][] = [
    ["id", "ID", (w) => w.id],
    ["kind", "Type", (w) => w.kind],
    ["ground_elev", "Ground (ft)", (w) => fmt(w.ground_elev)],
    ["depth", "Depth (ft)", (w) => fmt(w.depth)],
    ["wl_depth", "WL depth (ft)", (w) => fmt(w.wl_depth)],
    ["head", "Head (ft)", (w) => fmt(w.head)],
    ["wl_year", "WL year", (w) => (w.wl_year ? String(w.wl_year) : "—")],
    ["k", "K (ft/d)", (w) => fmt(w.k, 0)],
    ["screen", "Screen (ft)", (w) => (w.screen ? `${w.screen[0]}–${w.screen[1]}` : w.open_end ? "open end" : "—")],
    ["remarks", "Remarks", (w) => w.remarks],
  ];
  const rows = [...wells].sort((a, b) => {
    const va = a[sort.key] as unknown, vb = b[sort.key] as unknown;
    const r = va == null ? 1 : vb == null ? -1 : (va as number) < (vb as number) ? -1 : (va as number) > (vb as number) ? 1 : 0;
    return sort.asc ? r : -r;
  });
  return (
    <div className="table-wrap" style={{ maxHeight: 420 }}>
      <table className="tbl">
        <thead>
          <tr>{cols.map(([k, label]) => (
            <th key={k} className="sortable" onClick={() => setSort((s) => ({ key: k, asc: s.key === k ? !s.asc : true }))}>
              {label}{sort.key === k ? (sort.asc ? " ▲" : " ▼") : ""}
            </th>))}
          </tr>
        </thead>
        <tbody>
          {rows.map((w) => (
            <tr key={w.id}>{cols.map(([k, , f]) => <td key={k} className={k === "remarks" || k === "id" || k === "kind" ? "" : "num"}>{f(w)}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
