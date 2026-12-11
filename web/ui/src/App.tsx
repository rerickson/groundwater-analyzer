import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError } from "./lib/api";
import type { ModelResult, Project, SectionsPayload, Sensitivity, Status, WaterTable } from "./lib/types";
import { SettingsPanel, type SettingsDraft } from "./components/SettingsPanel";
import { Empty } from "./components/Plot";
import { DataView } from "./views/DataView";
import { SectionsView } from "./views/SectionsView";
import { WaterTableView } from "./views/WaterTableView";
import { ModelView } from "./views/ModelView";
import { SensitivityView } from "./views/SensitivityView";

type Tab = "data" | "sections" | "watertable" | "model" | "sensitivity";
const TABS: { key: Tab; label: string; icon: string }[] = [
  { key: "data", label: "Data", icon: "▦" },
  { key: "sections", label: "Cross sections", icon: "▤" },
  { key: "watertable", label: "Water table", icon: "◎" },
  { key: "model", label: "Flow model", icon: "▧" },
  { key: "sensitivity", label: "Sensitivity", icon: "◫" },
];

export default function App() {
  const [project, setProject] = useState<Project | null>(null);
  const [sections, setSections] = useState<SectionsPayload | null>(null);
  const [wt, setWt] = useState<WaterTable | null>(null);
  const [model, setModel] = useState<ModelResult | null>(null);
  const [sens, setSens] = useState<Sensitivity | null>(null);
  const [tab, setTab] = useState<Tab>("data");
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const guard = useCallback(async (label: string, fn: () => Promise<void>) => {
    setBusy(label); setError(null);
    try { await fn(); } catch (e) { setError(e instanceof Error ? e.message : String(e)); } finally { setBusy(null); }
  }, []);

  const applyStatus = (st: Status) => {
    if (!st.water_table) setWt(null);
    if (!st.model) setModel(null);
    if (!st.sensitivity) setSens(null);
    setProject((p) => (p ? { ...p, status: st } : p));
  };

  const loadExample = useCallback(() => guard("Loading sample example", async () => {
    // The API server may still be starting (first run installs packages): wait for it.
    let p: Project | null = null;
    for (let attempt = 0; !p; attempt++) {
      try { p = await api.openExample("sample"); }
      catch (e) {
        const down = e instanceof ApiError && (e.status === 0 || e.status >= 500 && e.status !== 501 && e.status !== 500);
        if (!down || attempt > 200) throw e;
        setBusy("Waiting for the GroundFlow Pro server to start (Start-Server.bat)");
        await new Promise((r) => setTimeout(r, 3000));
      }
    }
    setProject(p); setWt(null); setModel(null); setSens(null);
    setSections(await api.sections(p.id));
  }), [guard]);

  const started = useRef(false); // React StrictMode runs effects twice in development
  useEffect(() => { if (!started.current) { started.current = true; loadExample(); } }, [loadExample]);

  const runWt = () => project && guard("Contouring water table", async () => {
    const r = await api.runWaterTable(project.id);
    setWt(r); setProject((p) => (p ? { ...p, issues: r.issues } : p)); applyStatus(r.status); setTab("watertable");
  });
  const runModel = () => project && guard("Building and calibrating flow model", async () => {
    const r = await api.runModel(project.id);
    if (!wt) setWt(await api.runWaterTable(project.id));
    setModel(r); applyStatus(r.status); setTab("model");
  });
  const runSens = () => project && guard("Running sensitivity analysis", async () => {
    const r = await api.runSensitivity(project.id);
    setSens(r); applyStatus(r.status); setTab("sensitivity");
  });
  const runAll = () => project && guard("Running everything", async () => {
    const w = await api.runWaterTable(project.id); setWt(w); setProject((p) => (p ? { ...p, issues: w.issues } : p));
    setBusy("Building and calibrating flow model");
    const m = await api.runModel(project.id); setModel(m);
    setBusy("Running sensitivity analysis");
    const s = await api.runSensitivity(project.id); setSens(s); applyStatus(s.status);
    setTab("model");
  });

  const apply = (d: SettingsDraft) => project && guard("Applying settings", async () => {
    const r = await api.patchConfig(project.id, {
      section_ve: d.section_ve, section_panel_ft: d.section_panel_ft,
      water_table: { contour_interval_ft: d.contour_interval_ft, outlier_ft: d.outlier_ft, use_stream_points: d.use_stream_points, exclude: d.exclude },
      model: { recharge_in_yr: d.recharge_in_yr, thickness_ft: d.thickness_ft, cell_m: d.cell_m, head_sd_ft: d.head_sd_ft,
        calibrate: d.calibrate, k_split: d.k_split_on ? { axis: "x", value: d.k_split_value } : null },
    });
    setProject((p) => (p ? { ...p, config: r.config } : p));
    applyStatus(r.status);
    setSections(await api.sections(project.id));
    const stale = [!r.status.water_table && "water table", !r.status.model && "flow model", !r.status.sensitivity && "sensitivity"].filter(Boolean);
    setToast(stale.length ? `Settings applied. Re-run: ${stale.join(", ")}.` : "Settings applied.");
    setTimeout(() => setToast(null), 5000);
  });

  const st = project?.status;
  return (
    <div className="app">
      <nav className="side">
        <div className="brand">
          <svg width="30" height="30" viewBox="0 0 32 32"><rect width="32" height="32" rx="7" fill="#2c5aa0" /><path d="M4 20 Q10 14 16 20 T28 20" stroke="#9cd0ff" strokeWidth="3" fill="none" /><path d="M4 25 Q10 19 16 25 T28 25" stroke="#5aa0e6" strokeWidth="2" fill="none" /></svg>
          <div><b>GroundFlow Pro</b><small>Web preview</small></div>
        </div>
        {TABS.map((t) => {
          const done = t.key === "data" || (t.key === "sections" ? !!sections : t.key === "watertable" ? st?.water_table : t.key === "model" ? st?.model : st?.sensitivity);
          return (
            <button key={t.key} className={`nav ${tab === t.key ? "on" : ""}`} onClick={() => setTab(t.key)} disabled={!project}>
              <span className="ico">{t.icon}</span>{t.label}{done ? <span className="dot" title="Results ready" /> : null}
            </button>
          );
        })}
        <div className="side-foot">
          <div className="muted small">Project</div>
          <div className="proj">{project?.name ?? "—"}</div>
          <button className="btn ghost sm" onClick={loadExample} disabled={!!busy}>Reload example</button>
          <button className="btn ghost sm" disabled title="Import is coming in a later version">Import workbook…</button>
        </div>
      </nav>

      <main className="main">
        <header className="topbar">
          <div>
            <h1>{TABS.find((t) => t.key === tab)?.label}</h1>
            <div className="muted small">{project ? `${project.summary.wells} wells · ${Object.keys(project.summary.sections).length} sections · units: UTM m, feet, days` : "Connecting…"}</div>
          </div>
          <div className="row gap">
            <button className="btn" onClick={runWt} disabled={!project || !!busy}>Water table</button>
            <button className="btn" onClick={runModel} disabled={!project || !!busy}>Flow model</button>
            <button className="btn" onClick={runSens} disabled={!project || !!busy}>Sensitivity</button>
            <button className="btn primary" onClick={runAll} disabled={!project || !!busy}>▶ Run all</button>
            <a className={`btn ghost ${!project || !st?.water_table ? "disabled" : ""}`} href={project ? api.exportUrl(project.id) : undefined}
               title="PDF report, figures, results.json and MODFLOW 6 files">⭳ Export</a>
          </div>
        </header>
        {busy && <div className="busy"><span className="spinner" />{busy}…</div>}
        {error && <div className="error"><b>Something went wrong.</b> {error} <button className="btn ghost sm" onClick={() => setError(null)}>Dismiss</button></div>}
        {toast && <div className="toast">{toast}</div>}

        <div className="content">
          {!project ? (
            <Empty>{busy ? "Loading the sample example…" : "Start the GroundFlow Pro server, then reload this page."}</Empty>
          ) : tab === "data" ? (
            <DataView project={project} />
          ) : tab === "sections" ? (
            sections ? <SectionsView project={project} data={sections} /> : <Empty>Building sections…</Empty>
          ) : tab === "watertable" ? (
            wt ? <WaterTableView wt={wt} /> : <Empty action={<button className="btn primary" onClick={runWt} disabled={!!busy}>Contour water table</button>}>Contour the static water levels with universal kriging, flag outliers and show flow direction.</Empty>
          ) : tab === "model" ? (
            model ? <ModelView m={model} /> : <Empty action={<button className="btn primary" onClick={runModel} disabled={!!busy}>Build and calibrate model</button>}>Build a 2D steady-state flow model and calibrate K and river conductance to the measured water levels.</Empty>
          ) : (
            sens ? <SensitivityView s={sens} /> : <Empty action={<button className="btn primary" onClick={runSens} disabled={!!busy}>Run sensitivity analysis</button>}>Rank which inputs control the model: one-at-a-time tests, composite scaled sensitivity and a K–recharge check.</Empty>
          )}
        </div>
      </main>

      {project && <SettingsPanel project={project} busy={!!busy} onApply={apply} />}
    </div>
  );
}
