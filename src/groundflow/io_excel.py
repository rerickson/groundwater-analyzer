"""Excel workbook reader.

Expected layout (see docs/INPUT_TEMPLATE.md). Columns are matched by header
text, not position, so reordered or renamed-but-similar headers still load.

* "Well Data"  - one row per well: ID, UTM X(m), UTM Y(m), Elev, Depth, WL, Date,
                 Remarks (screen intervals), K (ft/d) ...
* "Well Coord" - ID, UTM X(m), UTM Y(m) for every point incl. stream points.
* Lithology/section sheets - any sheet with ID#, Top, Bottom, Elevation, Data
  columns (RockWorks-style). Each such sheet becomes a cross-section line.
"""
from __future__ import annotations
import datetime as dt
import os
import re
from typing import Optional

import openpyxl

from .data import Project, Well, LogWell, Interval, Issue, FT_PER_M
from . import lithology


def _norm(h) -> str:
    return re.sub(r"[^a-z0-9]", "", str(h or "").lower())


def _find_header(ws, required, max_scan=6):
    """Locate the header row; return (row_index, {key: col_index})."""
    for ri, row in enumerate(ws.iter_rows(min_row=1, max_row=max_scan, values_only=True), start=1):
        cells = [_norm(c) for c in row]
        found = {}
        for key, aliases in required.items():
            for ci, c in enumerate(cells):
                if any(c == a or (len(a) > 3 and c.startswith(a)) for a in aliases):
                    found[key] = ci
                    break
        if all(k in found for k, a in required.items() if not k.startswith("?")):
            return ri, found
    return None, {}


WELL_COLS = {
    "id": ["id", "wellid", "name"],
    "x": ["utmxm", "eastingm", "xm", "utmx"],
    "y": ["utmym", "northingm", "ym", "utmy"],
    "?elev": ["elevftmsl", "elev", "elevation", "groundelev"],
    "?depth": ["depthft", "depth", "totaldepth"],
    "?owner": ["owner"],
    "?wl": ["wlft", "wl", "swl", "depthtowater"],
    "?date": ["date", "wldate"],
    "?remarks": ["remarks", "comments"],
    "?k": ["kftd", "k", "kh", "hydraulicconductivity"],
}
COORD_COLS = {"id": ["id", "name"], "x": ["utmxm", "utmx"], "y": ["utmym", "utmy"]}
LOG_COLS = {"id": ["id"], "top": ["top"], "bottom": ["bottom"], "elev": ["elevation", "elev"],
            "data": ["data", "lithology", "description"], "?e": ["easting"], "?n": ["northing"]}


def _num(v) -> Optional[float]:
    if v is None or v == "" or (isinstance(v, str) and v.strip() in ("?", "-", "NA", "n/a")):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _date(v):
    if isinstance(v, (dt.datetime, dt.date)):
        return v.date().isoformat() if isinstance(v, dt.datetime) else v.isoformat(), v.year
    if v is None:
        return None, None
    m = re.search(r"(19|20)\d{2}", str(v))
    return str(v), (int(m.group(0)) if m else None)


SCREEN_RE = re.compile(r"(?:screen(?:ed)?|perf(?:orated|s)?)\s*([\d.]+)\s*(?:ft)?\s*[-–to]+\s*([\d.]+)", re.I)


def parse_screen(remarks: str):
    """Return ((top, bottom), reversed_flag, open_end)."""
    rem = remarks or ""
    m = SCREEN_RE.search(rem)
    oe = bool(re.search(r"\bO\.?E\.?\b|open[- ]end", rem, re.I))
    if not m:
        return None, False, oe
    a, b = float(m.group(1)), float(m.group(2))
    return (min(a, b), max(a, b)), a > b, oe


def load_project(path: str, name: Optional[str] = None) -> Project:
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    proj = Project(name=name or os.path.splitext(os.path.basename(path))[0], source_path=os.path.abspath(path))
    issues = proj.issues

    # ---- Well Data
    wsname = next((s for s in wb.sheetnames if _norm(s) in ("welldata", "wells")), None)
    if wsname is None:
        issues.append(Issue("error", "workbook", "No 'Well Data' sheet found."))
        return proj
    ws = wb[wsname]
    hr, cols = _find_header(ws, WELL_COLS)
    if hr is None:
        issues.append(Issue("error", wsname, "Could not find header row with ID, UTM X(m), UTM Y(m)."))
        return proj

    def g(row, key):
        c = cols.get(key) if key in cols else cols.get("?" + key)
        return row[c] if c is not None and c < len(row) else None

    for row in ws.iter_rows(min_row=hr + 1, values_only=True):
        wid = g(row, "id")
        if wid is None or str(wid).strip() == "":
            continue
        wid = str(wid).strip()
        x, y = _num(g(row, "x")), _num(g(row, "y"))
        if x is None or y is None:
            issues.append(Issue("warning", wid, "Missing coordinates; well skipped."))
            continue
        date_s, year = _date(g(row, "date"))
        rem = str(g(row, "remarks") or "")
        scr, rev, oe = parse_screen(rem)
        if rev:
            issues.append(Issue("warning", wid, f"Screen interval written top>bottom in remarks ('{rem}'); interpreted as {scr[0]:g}-{scr[1]:g} ft."))
        wl_raw = g(row, "wl")
        if wl_raw is not None and _num(wl_raw) is None:
            issues.append(Issue("info", wid, f"Water level '{wl_raw}' is not numeric; treated as missing."))
        if wid in proj.wells:
            issues.append(Issue("warning", wid, "Duplicate well ID; later row ignored."))
            continue
        proj.wells[wid] = Well(
            id=wid, x=x, y=y, ground_elev=_num(g(row, "elev")), depth=_num(g(row, "depth")),
            owner=str(g(row, "owner") or ""), water_level_depth=_num(wl_raw),
            water_level_date=date_s, water_level_year=year, k=_num(g(row, "k")),
            screen=scr, open_end=oe, remarks=rem)

    # ---- Coordinates of other points (stream points etc.)
    coord_sheet = next((s for s in wb.sheetnames if _norm(s) in ("wellcoord", "coordinates", "points")), None)
    coords = {}
    if coord_sheet:
        cws = wb[coord_sheet]
        hr2, c2 = _find_header(cws, COORD_COLS)
        if hr2:
            for row in cws.iter_rows(min_row=hr2 + 1, values_only=True):
                if row[c2["id"]] is None:
                    continue
                x, y = _num(row[c2["x"]]), _num(row[c2["y"]])
                if x is not None and y is not None:
                    coords[str(row[c2["id"]]).strip()] = (x, y)

    # ---- Lithology / section sheets
    _alias_noted = set()
    for sname in wb.sheetnames:
        lws = wb[sname]
        hr3, c3 = _find_header(lws, LOG_COLS, max_scan=3)
        if hr3 is None:
            continue
        logs = []
        cur = None
        for row in lws.iter_rows(min_row=hr3 + 1, values_only=True):
            if row[c3["id"]] is None:
                continue
            wid = str(row[c3["id"]]).strip()
            top, bot, el = _num(row[c3["top"]]), _num(row[c3["bottom"]]), _num(row[c3["elev"]])
            code = lithology.normalize(row[c3["data"]])
            if wid not in proj.wells and wid not in coords:
                cands = [k for k in proj.wells if k.lower().startswith(wid.lower()) or wid.lower().startswith(k.lower())]
                if len(cands) == 1:
                    if (sname, wid) not in _alias_noted:
                        issues.append(Issue("info", f"{sname}/{wid}", f"Matched to well '{cands[0]}' by name."))
                        _alias_noted.add((sname, wid))
                    wid = cands[0]
            if cur is None or cur.id != wid:
                if wid in proj.wells:
                    x, y = proj.wells[wid].x, proj.wells[wid].y
                elif wid in coords:
                    x, y = coords[wid]
                elif "?e" in c3 and _num(row[c3["?e"]]) is not None:
                    x, y = _num(row[c3["?e"]]) / FT_PER_M, _num(row[c3["?n"]]) / FT_PER_M
                    issues.append(Issue("info", f"{sname}/{wid}", "Coordinates taken from section sheet (ft converted to m)."))
                else:
                    issues.append(Issue("warning", f"{sname}/{wid}", "No coordinates; skipped."))
                    cur = None
                    continue
                cur = LogWell(id=wid, x=x, y=y, ground_elev=el)
                logs.append(cur)
                if wid in proj.wells and proj.wells[wid].ground_elev is not None and el is not None \
                        and abs(proj.wells[wid].ground_elev - el) > 0.5:
                    issues.append(Issue("warning", f"{sname}/{wid}",
                                        f"Ground elevation {el:g} differs from Well Data ({proj.wells[wid].ground_elev:g}); using {el:g} for this log."))
            elif el is not None and cur.ground_elev is not None and abs(el - cur.ground_elev) > 0.5:
                issues.append(Issue("warning", f"{sname}/{wid}",
                                    f"Elevation changes within log ({cur.ground_elev:g} vs {el:g}); first value used."))
            if code == "SWL":
                cur.swl_depth = top
                continue
            if code == "WATER":
                cur.is_water = True
                continue
            if top is None or bot is None:
                continue
            ivs = cur.intervals
            # merge splits caused by thin SWL marker rows
            if ivs and ivs[-1].unit == code and abs(ivs[-1].bottom - top) < 0.25:
                ivs[-1].bottom = bot
            else:
                if ivs and abs(ivs[-1].bottom - top) < 0.25:
                    top = ivs[-1].bottom
                ivs.append(Interval(top, bot, code, str(row[c3["data"]] or "")))
        if logs and any(lw.intervals for lw in logs):
            proj.sections[sname] = logs
            for lw in logs:
                if lw.is_water and lw.id not in proj.wells:
                    proj.wells[lw.id] = Well(id=lw.id, x=lw.x, y=lw.y, ground_elev=lw.ground_elev,
                                             kind="stream", remarks=f"from section {sname}")
    wb.close()
    return proj
