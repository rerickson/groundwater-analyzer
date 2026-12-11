import { useMemo } from "react";
import type { WaterTable } from "../lib/types";
import { Card, Plot, plotConfig } from "../components/Plot";
import { C, ERAS, FONT, era, fmt } from "../lib/style";

/** Flow arrows (down-gradient) sampled from a regular grid with null outside the clip area. */
export function flowArrows(gx: number[], gy: number[], z: (number | null)[][], every: number, lenKm: number) {
  const out: Partial<Plotly.Annotation>[] = [];
  for (let i = Math.floor(every / 2); i < gy.length - 1; i += every) {
    for (let j = Math.floor(every / 2); j < gx.length - 1; j += every) {
      const c = z[i]?.[j], xp = z[i]?.[j + 1], xm = z[i]?.[j - 1], yp = z[i + 1]?.[j], ym = z[i - 1]?.[j];
      if (c == null || xp == null || xm == null || yp == null || ym == null) continue;
      const dzdx = (xp - xm) / (gx[j + 1] - gx[j - 1]);
      const dzdy = (yp - ym) / (gy[i + 1] - gy[i - 1]);
      const n = Math.hypot(dzdx, dzdy);
      if (!n) continue;
      const u = -dzdx / n, v = -dzdy / n;
      out.push({ x: gx[j] + u * lenKm, y: gy[i] + v * lenKm, ax: gx[j], ay: gy[i], axref: "x", ayref: "y", xref: "x", yref: "y",
        showarrow: true, arrowhead: 2, arrowsize: 1.1, arrowwidth: 1.6, arrowcolor: C.flow, text: "" });
    }
  }
  return out;
}

export function WaterTableView({ wt }: { wt: WaterTable }) {
  const s = wt.summary;
  const fig = useMemo(() => {
    const zs = wt.z.flat().filter((v): v is number => v != null);
    const start = Math.floor(Math.min(...zs) / wt.interval) * wt.interval;
    const end = Math.ceil(Math.max(...zs) / wt.interval) * wt.interval;
    const data: Plotly.Data[] = [{
      type: "contour", x: wt.gx_km, y: wt.gy_km, z: wt.z as number[][], connectgaps: false,
      contours: { start, end, size: wt.interval, coloring: "fill", showlabels: true, labelfont: { size: 11, color: C.contour } },
      colorscale: "Blues", reversescale: true, opacity: 0.62, line: { color: C.contour, width: 1 },
      colorbar: { title: { text: "Head (ft)", side: "right" }, thickness: 12, len: 0.75 },
      hovertemplate: "Water table %{z:.1f} ft<extra></extra>",
    } as Plotly.Data];
    for (const e of [...ERAS, { color: "#999999", label: "date unknown", lo: 0, hi: 0 }]) {
      const pts = wt.points.filter((p) => p.used && p.kind === "well" && era(p.year).label === e.label);
      if (!pts.length) continue;
      data.push({ type: "scatter", mode: "markers", name: `WL measured ${e.label}`, x: pts.map((p) => p.x_km), y: pts.map((p) => p.y_km),
        marker: { size: 10, color: e.color, line: { color: "black", width: 0.8 } },
        text: pts.map((p) => `<b>${p.id}</b><br>Head ${fmt(p.head)} ft (${p.year ?? "?"})<br>Leave-one-out residual ${p.residual > 0 ? "+" : ""}${fmt(p.residual)} ft${p.flagged ? "<br><b>⚠ differs from neighbours</b>" : ""}`),
        hovertemplate: "%{text}<extra></extra>" });
    }
    const ex = wt.points.filter((p) => !p.used);
    data.push({ type: "scatter", mode: "markers", name: "Not contoured", x: ex.map((p) => p.x_km), y: ex.map((p) => p.y_km),
      marker: { size: 11, color: "white", symbol: ex.map((p) => (p.kind === "stream" ? "triangle-down" : "circle")),
        line: { color: ex.map((p) => (p.kind === "stream" ? C.water : "#7b3294")), width: 2 } },
      text: ex.map((p) => `<b>${p.id}</b><br>${fmt(p.head)} ft — ${p.reason}<br>Differs from surface by ${p.residual > 0 ? "+" : ""}${fmt(p.residual)} ft`),
      hovertemplate: "%{text}<extra></extra>" });
    const labels: Partial<Plotly.Annotation>[] = wt.points.map((p) => ({
      x: p.x_km, y: p.y_km, text: p.flagged ? `<b>${p.id} ${p.head.toFixed(0)} (${p.residual > 0 ? "+" : ""}${p.residual.toFixed(0)})</b>` : `${p.id} ${p.head.toFixed(0)}`,
      showarrow: false, xanchor: "left", yanchor: "bottom", xshift: 5, yshift: 2, font: { size: 9.5, color: p.flagged ? "#b30000" : "#222" },
      bgcolor: "rgba(255,255,255,0.6)",
    }));
    const span = wt.gx_km[wt.gx_km.length - 1] - wt.gx_km[0];
    const arrows = flowArrows(wt.gx_km, wt.gy_km, wt.z, Math.max(3, Math.round(wt.gx_km.length / 10)), span / 40);
    const layout: Partial<Plotly.Layout> = {
      autosize: true, height: 720, font: FONT, margin: { l: 60, r: 20, t: 10, b: 50 }, annotations: [...arrows, ...labels],
      xaxis: { title: { text: "UTM Easting (km)" }, range: [wt.gx_km[0], wt.gx_km[wt.gx_km.length - 1]], gridcolor: C.grid, zeroline: false },
      yaxis: { title: { text: "UTM Northing (km)" }, range: [wt.gy_km[0], wt.gy_km[wt.gy_km.length - 1]], gridcolor: C.grid, zeroline: false, scaleanchor: "x", scaleratio: 1 },
      legend: { orientation: "h", y: -0.1 }, plot_bgcolor: "white", paper_bgcolor: "white",
    };
    return { data, layout };
  }, [wt]);

  return (
    <div className="stack">
      <div className="tiles">
        <div className="tile"><div className="tile-v">{s.n_used}</div><div className="tile-l">Wells contoured</div></div>
        <div className="tile"><div className="tile-v">{fmt(s.gradient_ft_per_1000ft, 1)}</div><div className="tile-l">Gradient (ft / 1,000 ft)</div></div>
        <div className="tile"><div className="tile-v">{fmt(s.flow_azimuth_deg, 0)}°</div><div className="tile-l">Regional flow azimuth</div></div>
        <div className="tile"><div className="tile-v">{fmt(s.loo_rmse_ft, 1)} ft</div><div className="tile-l">Leave-one-out RMSE</div></div>
        <div className={`tile ${s.flagged.length ? "warn" : ""}`}><div className="tile-v">{s.flagged.length}</div><div className="tile-l">Interior outliers</div></div>
      </div>
      <Card title={`Water-table contours (${wt.interval}-ft interval)`} right={<span className="muted small">Universal kriging · flow arrows down-gradient</span>}>
        <Plot data={fig.data} layout={fig.layout} config={plotConfig} style={{ width: "100%" }} useResizeHandler />
        {s.notes.length > 0 && <ul className="notes">{s.notes.map((n, i) => <li key={i}>{n}</li>)}</ul>}
      </Card>
      {s.excluded.length > 0 && (
        <Card title="Points not used for contouring">
          <table className="tbl">
            <thead><tr><th>Point</th><th>Reason</th><th className="num">Difference from surface (ft)</th></tr></thead>
            <tbody>{s.excluded.map((e) => <tr key={e.id}><td>{e.id}</td><td>{e.reason}</td><td className="num">{e.residual > 0 ? "+" : ""}{fmt(e.residual)}</td></tr>)}</tbody>
          </table>
        </Card>
      )}
    </div>
  );
}
