import type { Sensitivity } from "../lib/types";
import { Card, Plot, plotConfig } from "../components/Plot";
import { C, FONT, fmt } from "../lib/style";

export function SensitivityView({ s }: { s: Sensitivity }) {
  const rows = [...s.rows].reverse(); // largest at top in a horizontal bar chart
  const names = rows.map((r) => r.parameter);
  const maxDh = Math.max(...s.rows.flatMap((r) => r.mean_dh)) * 1.35 + 0.5;
  const base = { font: FONT, plot_bgcolor: "white", paper_bgcolor: "white" };

  const tornado = {
    data: [
      { type: "bar", orientation: "h", y: names, x: rows.map((r) => -r.mean_dh[0]), name: "Low value", marker: { color: C.neg },
        text: rows.map((r) => r.low), textposition: "outside", customdata: rows.map((r) => r.mean_dh[0]), hovertemplate: "%{y} %{text}: %{customdata:.2f} ft<extra></extra>" },
      { type: "bar", orientation: "h", y: names, x: rows.map((r) => r.mean_dh[1]), name: "High value", marker: { color: C.pos },
        text: rows.map((r) => r.high), textposition: "outside", hovertemplate: "%{y} %{text}: %{x:.2f} ft<extra></extra>" },
    ] as Plotly.Data[],
    layout: { ...base, autosize: true, height: 430, barmode: "overlay", margin: { l: 200, r: 30, t: 10, b: 50 },
      xaxis: { title: { text: "Mean change in simulated head at wells (ft)" }, range: [-maxDh, maxDh], gridcolor: C.grid,
        tickvals: [-8, -6, -4, -2, 0, 2, 4, 6, 8], ticktext: ["8", "6", "4", "2", "0", "2", "4", "6", "8"] },
      yaxis: { automargin: true }, legend: { orientation: "h", y: -0.18 } } as Partial<Plotly.Layout>,
  };

  const rmse = {
    data: [
      ...rows.map((r) => ({ type: "scatter", mode: "lines", x: r.rmse, y: [r.parameter, r.parameter], line: { color: "#bbb", width: 2 }, hoverinfo: "skip", showlegend: false })),
      { type: "scatter", mode: "markers", name: "Low value", x: rows.map((r) => r.rmse[0]), y: names, marker: { color: C.neg, size: 10 }, hovertemplate: "%{y}: RMSE %{x:.2f} ft<extra>low</extra>" },
      { type: "scatter", mode: "markers", name: "High value", x: rows.map((r) => r.rmse[1]), y: names, marker: { color: C.pos, size: 10 }, hovertemplate: "%{y}: RMSE %{x:.2f} ft<extra>high</extra>" },
    ] as Plotly.Data[],
    layout: { ...base, autosize: true, height: 430, margin: { l: 200, r: 20, t: 10, b: 50 },
      shapes: [{ type: "line", x0: s.base.rmse, x1: s.base.rmse, yref: "paper", y0: 0, y1: 1, line: { dash: "dash", color: "black", width: 1 } }],
      xaxis: { title: { text: `RMSE vs observed heads (ft) — calibrated ${s.base.rmse.toFixed(1)}` }, gridcolor: C.grid },
      yaxis: { automargin: true }, legend: { orientation: "h", y: -0.18 } } as Partial<Plotly.Layout>,
  };

  const css = [...s.css].reverse();
  const cssFig = {
    data: [{ type: "bar", orientation: "h", y: css.map((c) => c.parameter), x: css.map((c) => c.css), marker: { color: C.contour },
      text: css.map((c) => c.css.toFixed(2)), textposition: "outside", hovertemplate: "%{y}: %{x:.3f}<extra></extra>" }] as Plotly.Data[],
    layout: { ...base, autosize: true, height: 320, margin: { l: 200, r: 40, t: 10, b: 45 },
      xaxis: { title: { text: "Composite scaled sensitivity (–)" }, gridcolor: C.grid, range: [0, Math.max(...s.css.map((c) => c.css)) * 1.18] },
      yaxis: { automargin: true } } as Partial<Plotly.Layout>,
  };

  const kr = s.k_recharge_check;
  return (
    <div className="stack">
      <div className="callout">
        <div>
          <div className="callout-k">Most sensitive parameter (information in head data)</div>
          <div className="callout-v">{s.most_sensitive}</div>
        </div>
        <div>
          <div className="callout-k">Largest head change in this test</div>
          <div className="callout-v">{s.rows[0].parameter}</div>
        </div>
        <div>
          <div className="callout-k">Calibrated RMSE · river gain</div>
          <div className="callout-v">{fmt(s.base.rmse, 1)} ft · {fmt(s.base.river_gain_cfs, 0)} cfs</div>
        </div>
      </div>
      {s.notes.length > 0 && <Card title="What this means"><ul className="notes">{s.notes.map((n, i) => <li key={i}>{n}</li>)}</ul></Card>}
      <div className="grid-2">
        <Card title="Head sensitivity (one parameter at a time)"><Plot data={tornado.data} layout={tornado.layout} config={plotConfig} style={{ width: "100%" }} useResizeHandler /></Card>
        <Card title="Effect on calibration fit"><Plot data={rmse.data} layout={rmse.layout} config={plotConfig} style={{ width: "100%" }} useResizeHandler /></Card>
      </div>
      <div className="grid-2">
        <Card title="Composite scaled sensitivity (Hill & Tiedeman, 2007)"><Plot data={cssFig.data} layout={cssFig.layout} config={plotConfig} style={{ width: "100%" }} useResizeHandler /></Card>
        <Card title="Results table">
          <div className="table-wrap" style={{ maxHeight: 320 }}>
            <table className="tbl compact">
              <thead><tr><th>Parameter</th><th>Change</th><th className="num">Mean Δh (ft)</th><th className="num">RMSE (ft)</th><th className="num">River gain (cfs)</th></tr></thead>
              <tbody>{s.rows.map((r) => (
                <tr key={r.parameter}><td>{r.parameter}</td><td className="nowrap">{r.low} / {r.high}</td>
                  <td className="num">{fmt(r.mean_dh[0])} / {fmt(r.mean_dh[1])}</td><td className="num">{fmt(r.rmse[0])} / {fmt(r.rmse[1])}</td>
                  <td className="num">{fmt(r.river_gain_cfs[0], 0)} / {fmt(r.river_gain_cfs[1], 0)}</td></tr>))}
              </tbody>
            </table>
          </div>
          <p className="muted small">K–recharge check: doubling all K and recharge together changes heads {fmt(kr.mean_dh as number, 1)} ft but river gain goes from {fmt(kr.base_river_gain_cfs as number, 0)} to {fmt(kr.river_gain_cfs as number, 0)} cfs.</p>
        </Card>
      </div>
    </div>
  );
}
