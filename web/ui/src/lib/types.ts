// Shapes returned by the GroundFlow Pro API (src/groundflow_server/serializers.py).

export type Severity = "error" | "warning" | "info";
export interface Issue { severity: Severity; where: string; message: string }

export interface WellRow {
  id: string; kind: "well" | "stream"; x: number; y: number;
  ground_elev: number | null; depth: number | null; wl_depth: number | null; head: number | null;
  wl_year: number | null; k: number | null; screen: [number, number] | null; open_end: boolean;
  owner: string; remarks: string;
}

export interface RiverDef { name: string; points: string[]; conductance: number; bed_depth_ft: number }
export interface ProjectConfig {
  workbook: string;
  section_ve: number;
  section_panel_ft: number;
  water_table: {
    exclude: string[]; use_stream_points: boolean; variogram: string; drift: boolean;
    cell_m: number; buffer_km: number; outlier_ft: number; contour_interval_ft: number;
  };
  model: {
    cell_m: number; bounds: number[] | null; margin_m: number; chd_edges: string[] | null;
    recharge_in_yr: number; thickness_ft: number; k_split: { axis: string; value: number } | null;
    rivers: RiverDef[]; head_sd_ft: number; k_prior_sd_ln: number; cond_prior_sd_ln: number; calibrate: boolean;
  };
  sensitivity: {
    multiplier_lo: number; multiplier_hi: number; boundary_shift_ft: number; stage_shift_ft: number; zone_shift_m: number;
  };
}

export interface Status { sections: boolean; water_table: boolean; model: boolean; sensitivity: boolean }

export interface Project {
  id: string; name: string;
  summary: { name: string; wells: number; stream_points: number; with_water_level: number; with_k: number; sections: Record<string, number> };
  wells: WellRow[]; issues: Issue[]; config: ProjectConfig;
  units: { code: string; name: string }[];
  section_lines: Record<string, { id: string; x: number; y: number }[]>;
  status: Status;
}

export interface Interval { top: number; bottom: number; unit: string; raw: string }
export interface SectionWell {
  id: string; d_ft: number; ground: number; is_water: boolean; swl_elev: number | null; td_elev: number;
  k: number | null; open_end: boolean; screen: [number, number] | null; intervals: Interval[];
}
export interface Section {
  name: string; ends: [string, string]; length_ft: number;
  xs: number[]; ground: number[]; td: number[];
  layers: { unit: string; top: number[]; bottom: number[] | null }[];
  water_table: [number, number][]; wells: SectionWell[]; notes: string[];
}
export interface SectionsPayload { sections: Section[]; ve: number; panel_ft: number }

export interface WtPoint {
  id: string; x_km: number; y_km: number; head: number; year: number | null; kind: "well" | "stream";
  used: boolean; reason: string; residual: number; flagged: boolean; on_hull: boolean;
}
export interface WaterTable {
  gx_km: number[]; gy_km: number[]; z: (number | null)[][]; points: WtPoint[]; interval: number;
  summary: {
    n_used: number; loo_rmse_ft: number; gradient_ft_per_1000ft: number; flow_azimuth_deg: number;
    flagged: { id: string; residual: number }[]; excluded: { id: string; reason: string; residual: number }[]; notes: string[];
  };
}

export interface ModelResult {
  xc_km: number[]; yc_km: number[]; head: (number | null)[][]; observed_surface: (number | null)[][];
  rivers: { name: string; x_km: number[]; y_km: number[] }[];
  edges: Record<string, { x_km: number[]; y_km: number[] }>;
  k_split: { axis: string; value: number } | null;
  obs: { id: string; x_km: number; y_km: number; observed: number; simulated: number; residual: number }[];
  params: { name: string; value: number; prior: number; unit: string }[];
  fixed: { recharge_in_yr: number; thickness_ft: number; bed_depth_ft: number };
  stats: { n_obs: number; rmse_ft: number; mean_error_ft: number; mae_ft: number; head_range_ft: number; rmse_pct_range: number };
  budget: { item: string; afy: number; cfs?: number }[];
  closure_ft3d: number; grid: { nrow: number; ncol: number; cell_m: number; bounds: number[] };
  chd_edges: string[]; head_sd_ft: number;
}

export interface SensRow { parameter: string; low: string; high: string; mean_dh: number[]; rmse: number[]; river_gain_cfs: number[] }
export interface Sensitivity {
  rows: SensRow[]; css: { parameter: string; css: number }[]; most_sensitive: string; notes: string[];
  k_recharge_check: Record<string, number | string | boolean>; base: { rmse: number; river_gain_cfs: number };
}
