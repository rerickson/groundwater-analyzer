import { useEffect, useState } from "react";
import type { Project, ProjectConfig } from "../lib/types";

export interface SettingsDraft {
  section_ve: number; section_panel_ft: number;
  contour_interval_ft: number; outlier_ft: number; use_stream_points: boolean; exclude: string[];
  recharge_in_yr: number; thickness_ft: number; cell_m: number; head_sd_ft: number;
  k_split_on: boolean; k_split_value: number; calibrate: boolean;
}

export function draftFrom(c: ProjectConfig): SettingsDraft {
  return {
    section_ve: c.section_ve, section_panel_ft: c.section_panel_ft,
    contour_interval_ft: c.water_table.contour_interval_ft, outlier_ft: c.water_table.outlier_ft,
    use_stream_points: c.water_table.use_stream_points, exclude: [...c.water_table.exclude],
    recharge_in_yr: c.model.recharge_in_yr, thickness_ft: c.model.thickness_ft, cell_m: c.model.cell_m, head_sd_ft: c.model.head_sd_ft,
    k_split_on: !!c.model.k_split, k_split_value: c.model.k_split?.value ?? 0, calibrate: c.model.calibrate,
  };
}

export function SettingsPanel(props: { project: Project; busy: boolean; onApply: (d: SettingsDraft) => void }) {
  const { project } = props;
  const [d, setD] = useState<SettingsDraft>(() => draftFrom(project.config));
  useEffect(() => setD(draftFrom(project.config)), [project.config]);
  const dirty = JSON.stringify(d) !== JSON.stringify(draftFrom(project.config));
  const set = <K extends keyof SettingsDraft>(k: K, v: SettingsDraft[K]) => setD((x) => ({ ...x, [k]: v }));
  const wells = project.wells.filter((w) => w.kind === "well" && w.head != null).map((w) => w.id);
  const num = (k: keyof SettingsDraft, label: string, unit: string, min: number, max: number, step = 1, hint?: string) => (
    <label className="field" title={hint}>
      <span>{label}</span>
      <span className="input-unit">
        <input type="number" value={d[k] as number} min={min} max={max} step={step}
               onChange={(e) => set(k, Math.min(max, Math.max(min, Number(e.target.value))) as never)} />
        <em>{unit}</em>
      </span>
    </label>
  );

  return (
    <aside className="settings">
      <div className="settings-h">
        <h2>Settings</h2>
        <button className="btn primary sm" disabled={!dirty || props.busy} onClick={() => props.onApply(d)}>Apply</button>
      </div>
      {dirty && <p className="hint">Unsaved changes. Apply, then re-run the affected steps.</p>}

      <fieldset>
        <legend>Cross sections</legend>
        {num("section_ve", "Vertical exaggeration", "×", 1, 10, 0.5, "Groundwater sections should not exceed 10×")}
        {num("section_panel_ft", "Panel length", "ft", 2000, 100000, 500)}
      </fieldset>

      <fieldset>
        <legend>Water table</legend>
        {num("contour_interval_ft", "Contour interval", "ft", 1, 100)}
        {num("outlier_ft", "Outlier threshold", "ft", 1, 100)}
        <label className="check"><input type="checkbox" checked={d.use_stream_points} onChange={(e) => set("use_stream_points", e.target.checked)} />Use stream points as control</label>
        <div className="field-label">Exclude wells <span className="muted">({d.exclude.length})</span></div>
        <div className="checklist">
          {wells.map((id) => (
            <label key={id} className="check">
              <input type="checkbox" checked={d.exclude.includes(id)}
                     onChange={(e) => set("exclude", e.target.checked ? [...d.exclude, id] : d.exclude.filter((x) => x !== id))} />
              {id}
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset>
        <legend>Flow model</legend>
        {num("recharge_in_yr", "Recharge", "in/yr", 0, 100, 0.5)}
        {num("thickness_ft", "Saturated thickness", "ft", 1, 2000, 5)}
        {num("cell_m", "Cell size", "m", 50, 2000, 25)}
        {num("head_sd_ft", "Head uncertainty σ", "ft", 0.5, 100, 0.5)}
        <label className="check"><input type="checkbox" checked={d.k_split_on} onChange={(e) => set("k_split_on", e.target.checked)} />Two K zones split at easting</label>
        {d.k_split_on && num("k_split_value", "Split easting", "m", 0, 1e7, 500)}
        <label className="check"><input type="checkbox" checked={d.calibrate} onChange={(e) => set("calibrate", e.target.checked)} />Calibrate K and river conductance</label>
        <div className="field-label">Rivers</div>
        <p className="muted small">{project.config.model.rivers.map((r) => `${r.name}: ${r.points.join(" → ")}`).join("; ") || "none"}</p>
      </fieldset>
    </aside>
  );
}
