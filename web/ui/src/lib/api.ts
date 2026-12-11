import type { Project, ProjectConfig, SectionsPayload, WaterTable, ModelResult, Sensitivity, Status, Issue } from "./types";

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`/api${path}`, { headers: { "Content-Type": "application/json" }, ...init });
  } catch {
    throw new ApiError(0, "Cannot reach the GroundFlow Pro server. Is it running? (Start-Server.bat, port 8000)");
  }
  if (!res.ok) {
    let msg = `${res.status} ${res.statusText}`;
    try { const j = await res.json(); if (j?.detail) msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail); } catch { /* not JSON */ }
    if (res.status === 502 || res.status === 504) msg = "The GroundFlow Pro server is not running on port 8000.";
    throw new ApiError(res.status, msg);
  }
  return res.json() as Promise<T>;
}

type Patch = Partial<{ section_ve: number; section_panel_ft: number; water_table: Partial<ProjectConfig["water_table"]>; model: Partial<ProjectConfig["model"]> }>;

export const api = {
  health: () => call<{ status: string; version: string }>("/health"),
  openExample: (key: string) => call<Project>(`/examples/${key}/open`, { method: "POST" }),
  project: (id: string) => call<Project>(`/projects/${id}`),
  patchConfig: (id: string, patch: Patch) =>
    call<{ config: ProjectConfig; status: Status }>(`/projects/${id}/config`, { method: "PATCH", body: JSON.stringify(patch) }),
  sections: (id: string) => call<SectionsPayload>(`/projects/${id}/sections`),
  runWaterTable: (id: string) => call<WaterTable & { issues: Issue[]; status: Status }>(`/projects/${id}/water-table`, { method: "POST" }),
  runModel: (id: string) => call<ModelResult & { status: Status }>(`/projects/${id}/model`, { method: "POST" }),
  runSensitivity: (id: string) => call<Sensitivity & { status: Status }>(`/projects/${id}/sensitivity`, { method: "POST" }),
  exportUrl: (id: string) => `/api/projects/${id}/export.zip`,
  resultsUrl: (id: string) => `/api/projects/${id}/results.json`,
};
