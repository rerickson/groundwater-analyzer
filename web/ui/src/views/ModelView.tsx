import { useMemo } from "react";
import type { ModelResult } from "../lib/types";
import { Card, Plot, plotConfig } from "../components/Plot";
import { C, FONT, fmt } from "../lib/style";
import { flowArrows } from "./WaterTableView";

export function ModelView({ m }: { m: ModelResult }) {
  const st = m.stats;
  const map = useMemo(() => {
    const zs = m.head.flat().filter((v): v is number => v != null);
    const start = Math.floor(Math.min(...zs) / 10) * 10, end = Math.ceil(Math.max(...zs) / 10) * 10;
    const data: Plotly.Data[] = [
      { type: "contour", x: m.xc_km, y: m.yc_km, z: m.head as number[][], name: "Simulated",
        contours: { start, end, size: 10, coloring: "fill", showlabels: true, labelfont: { size: 11, color: C.contour } },
        colorscale: "Blues", reversescale: true, opacity: 0.55, line: { color: C.contour, width: 1 },
        colorbar: { title: { text: "Simulated head (ft)", side: "right" }, thickness: 12, len: 0.7 },
        hovertemplate: "Simulated %{z:.1f} ft<extra></extra>" } as Plotly.Data,
      { type: "contour", x: m.xc_km, y: m.yc_km, z: m.observed_surface as number[][], name: "Kriged (observed)", showscale: false,
        contours: { start, end, size: 10, coloring: "none" }, line: { color: "#7a7a7a", width: 1, dash: "dash" }, hoverinfo: "skip" } as Plotly.Data,
    ];
    for (const r of m.rivers)
      data.push({ type: "scatter", mode: "markers", name: `${r.name} (river cells)`, x: r.x_km, y: r.y_km,
        marker: { symbol: "square", size: 6, color: "#1f8fd6" }, hovertemplate: `${r.name}<extra></extra>` });
    const ex = Object.values(m.edges);
    data.push({ type: "scatter", mode: "markers", name: "Specified-head boundary", x: ex.flatMap((e) => e.x_km), y: ex.flatMap((e) => e.y_km),
      marker: { symbol: "square", size: 4, color: "rgba(0,0,0,0.3)" }, hoverinfo: "skip" });
    const sign = (o: { residual: number }) => o.residual > 0;
    for (const [pos, name, color] of [[true, "Simulated > observed", C.pos], [false, "Simulated < observed", C.neg]] as const) {
      const o = m.obs.filter((x) => sign(x) === pos);
      data.push({ type: "scatter", mode: "text+markers", name, x: o.map((p) => p.x_km), y: o.map((p) => p.y_km),
        text: o.map((p) => `${p.id} ${p.residual > 0 ? "+" : ""}${p.residual.toFixed(0)}`), textposition: "top right", textfont: { size: 9 },
        marker: { size: o.map((p) => 6 + Math.abs(p.residual) * 0.9), color, opacity: 0.85, line: { color: "black", width: 0.6 } },
        customdata: o.map((p) => [p.observed, p.simulated, p.residual]),
        hovertemplate: "<b>%{text}</b><br>Observed %{customdata[0]:.1f} ft<br>Simulated %{customdata[1]:.1f} ft<extra></extra>" });
    }
    const span = m.xc_km[m.xc_km.length - 1] - m.xc_km[0];
    const shapes: Partial<Plotly.Shape>[] = m.k_split && m.k_split.axis === "x"
      ? [{ type: "line", x0: m.k_split.value / 1000, x1: m.k_split.value / 1000, yref: "paper", y0: 0, y1: 1, line: { color: "#7b3294", dash: "dot", width: 1.5 } }]
      : [];
    const layout: Partial<Plotly.Layout> = {
      autosize: true, height: 640, font: FONT, margin: { l: 60, r: 20, t: 10, b: 50 }, shapes,
      annotations: flowArrows(m.xc_km, m.yc_km, m.head, Math.max(3, Math.round(m.xc_km.length / 14)), span / 45),
      xaxis: { title: { text: "UTM Easting (km)" }, gridcolor: C.grid, zeroline: false },
      yaxis: { title: { text: "UTM Northing (km)" }, gridcolor: C.grid, zeroline: false, scaleanchor: "x", scaleratio: 1 },
      legend: { orientation: "h", y: -0.12 }, plot_bgcolor: "white", paper_bgcolor: "white",
    };
    return { data, layout };
  }, [m]);

  const scatter = useMemo(() => {
    const all = m.obs.flatMap((o) => [o.observed, o.simulated]);
    const lo = Math.floor(Math.min(...all) / 10) * 10 - 10, hi = Math.ceil(Math.max(...all) / 10) * 10 + 10;
    return {
      data: [
        { type: "scatter", x: [lo, hi, hi, lo], y: [lo - m.head_sd_ft, hi - m.head_sd_ft, hi + m.head_sd_ft, lo + m.head_sd_ft], fill: "toself", mode: "none", fillcolor: "rgba(0,0,0,0.06)", hoverinfo: "skip", showlegend: false },
        { type: "scatter", x: [lo, hi], y: [lo, hi], mode: "lines", line: { color: "black", width: 1 }, hoverinfo: "skip", showlegend: false },
        { type: "scatter", mode: "markers", x: m.obs.map((o) => o.observed), y: m.obs.map((o) => o.simulated), text: m.obs.map((o) => o.id),
          marker: { size: 8, color: C.contour }, hovertemplate: "%{text}<br>obs %{x:.1f} · sim %{y:.1f}<extra></extra>", showlegend: false },
      ] as Plotly.Data[],
      layout: { autosize: true, height: 340, font: FONT, margin: { l: 55, r: 10, t: 10, b: 45 }, plot_bgcolor: "white", paper_bgcolor: "white",
        xaxis: { title: { text: "Observed head (ft)" }, range: [lo, hi], gridcolor: C.grid }, yaxis: { title: { text: "Simulated head (ft)" }, range: [lo, hi], gridcolor: C.grid, scaleanchor: "x" } } as Partial<Plotly.Layout>,
    };
  }, [m]);

  const hist = {
    data: [{ type: "histogram", x: m.obs.map((o) => o.residual), xbins: { size: 5 }, marker: { color: C.contour, line: { color: "white", width: 1 } }, hovertemplate: "%{x}: %{y} wells<extra></extra>" }] as Plotly.Data[],
    layout: { autosize: true, height: 340, font: FONT, margin: { l: 45, r: 10, t: 10, b: 45 }, bargap: 0.05, plot_bgcolor: "white", paper_bgcolor: "white",
      xaxis: { title: { text: "Residual, simulated − observed (ft)" }, gridcolor: C.grid }, yaxis: { title: { text: "Wells" }, gridcolor: C.grid } } as Partial<Plotly.Layout>,
  };

  return (
    <div className="stack">
      <div className="tiles">
        <div className="tile"><div className="tile-v">{fmt(st.rmse_ft, 1)} ft</div><div className="tile-l">RMSE ({st.n_obs} wells)</div></div>
        <div className="tile"><div className="tile-v">{fmt(st.rmse_pct_range, 1)}%</div><div className="tile-l">RMSE / head range</div></div>
        <div className="tile"><div className="tile-v">{st.mean_error_ft > 0 ? "+" : ""}{fmt(st.mean_error_ft, 1)} ft</div><div className="tile-l">Mean error</div></div>
        {m.budget.filter((b) => b.cfs != null).map((b) => (
          <div className="tile" key={b.item}><div className="tile-v">{fmt(b.cfs, 0)} cfs</div><div className="tile-l">{b.item} gain</div></div>
        ))}
        <div className="tile"><div className="tile-v">{Math.abs(m.closure_ft3d) < 1e-3 ? "≈ 0" : fmt(m.closure_ft3d, 3)}</div><div className="tile-l">Water-balance error (ft³/d)</div></div>
      </div>
      <Card title="Simulated water table and residuals" right={<span className="muted small">{m.grid.nrow} × {m.grid.ncol} cells of {m.grid.cell_m} m · specified heads on {m.chd_edges.join(" & ")} edges</span>}>
        <Plot data={map.data} layout={map.layout} config={plotConfig} style={{ width: "100%" }} useResizeHandler />
      </Card>
      <div className="grid-3">
        <Card title={`Simulated vs observed (band ±${m.head_sd_ft} ft)`}><Plot data={scatter.data} layout={scatter.layout} config={plotConfig} style={{ width: "100%" }} useResizeHandler /></Card>
        <Card title="Residuals"><Plot data={hist.data} layout={hist.layout} config={plotConfig} style={{ width: "100%" }} useResizeHandler /></Card>
        <Card title="Parameters and water budget">
          <table className="tbl compact">
            <thead><tr><th>Parameter</th><th className="num">Calibrated</th><th className="num">Prior</th></tr></thead>
            <tbody>
              {m.params.map((p) => <tr key={p.name}><td>{p.name}</td><td className="num">{fmt(p.value, 0)} <span className="muted">{p.unit}</span></td><td className="num muted">{fmt(p.prior, 0)}</td></tr>)}
              <tr><td>Recharge (fixed)</td><td className="num">{fmt(m.fixed.recharge_in_yr, 1)} <span className="muted">in/yr</span></td><td /></tr>
              <tr><td>Saturated thickness (assumed)</td><td className="num">{fmt(m.fixed.thickness_ft, 0)} <span className="muted">ft</span></td><td /></tr>
            </tbody>
          </table>
          <table className="tbl compact" style={{ marginTop: 12 }}>
            <thead><tr><th>Budget (+ into aquifer)</th><th className="num">acre-ft/yr</th></tr></thead>
            <tbody>{m.budget.map((b) => <tr key={b.item}><td>{b.item}</td><td className="num">{fmt(b.afy, 0)}</td></tr>)}</tbody>
          </table>
        </Card>
      </div>
    </div>
  );
}
