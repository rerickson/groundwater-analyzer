// Display styling (mirrors groundflow_viz/style.py so web and desktop figures match).

export const UNIT_STYLE: Record<string, { color: string; pattern: "" | "x" | "-" | "." | "+" | "/" }> = {
  FILL: { color: "#BDBDBD", pattern: "x" },
  FINE: { color: "#8D9A6B", pattern: "-" },
  CRS: { color: "#E8A25A", pattern: "." },
  CEM: { color: "#C98B5B", pattern: "." },
  OUT: { color: "#F3DC8B", pattern: "" },
  BEDROCK: { color: "#9E9AC8", pattern: "+" },
  UNK: { color: "#E0E0E0", pattern: "" },
};

export const C = {
  water: "#1f5fbf",
  screen: "#c0392b",
  contour: "#1b3a6b",
  flow: "#c0392b",
  pos: "#d7301f",
  neg: "#2c7bb6",
  grid: "rgba(0,0,0,0.07)",
  ink: "#1d2633",
  muted: "#5b6677",
};

export const ERAS: { lo: number; hi: number; color: string; label: string }[] = [
  { lo: 1900, hi: 1985, color: "#7b3294", label: "before 1985" },
  { lo: 1985, hi: 1995, color: "#e66101", label: "1985–1994" },
  { lo: 1995, hi: 2003, color: "#1a9641", label: "1995–2002" },
  { lo: 2003, hi: 2100, color: "#0571b0", label: "2003 and later" },
];

export function era(year: number | null) {
  if (year == null) return { color: "#999999", label: "date unknown" };
  return ERAS.find((e) => year >= e.lo && year < e.hi) ?? { color: "#999999", label: "date unknown" };
}

export const FONT = { family: "Inter, Segoe UI, system-ui, sans-serif", size: 12, color: C.ink };

export const fmt = (v: number | null | undefined, d = 1) =>
  v == null || Number.isNaN(v) ? "—" : v.toLocaleString(undefined, { maximumFractionDigits: d, minimumFractionDigits: d });
