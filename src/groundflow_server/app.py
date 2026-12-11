"""GroundFlow Pro local web API (FastAPI).

A thin HTTP layer over `groundflow.pipeline.Session` — the same service layer
the desktop app uses. Projects live in memory for this proof of concept.

    python -m groundflow_server            # http://127.0.0.1:8000  (docs at /docs)
"""
from __future__ import annotations
import os
import shutil
import tempfile
import threading
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from starlette.background import BackgroundTask

from groundflow import __version__
from groundflow.config import ProjectConfig
from groundflow.pipeline import Session

from . import serializers as S


def examples_dir() -> Path:
    env = os.environ.get("GROUNDFLOW_EXAMPLES")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[2] / "examples"


EXAMPLES = {
    "sample": dict(title="Sample valley (anonymized)",
                      description="35 wells, 2 cross-section lines, one river; outwash aquifer.",
                      workbook="Sample_Wells.xlsx", config="sample.gfp.json"),
}


@dataclass
class Entry:
    session: Session
    name: str
    lock: threading.Lock = field(default_factory=threading.Lock)


PROJECTS: dict[str, Entry] = {}

app = FastAPI(title="GroundFlow Pro API", version=__version__,
              description="Local API over the groundflow core library (proof of concept).")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])


def _get(pid: str) -> Entry:
    e = PROJECTS.get(pid)
    if e is None:
        raise HTTPException(404, f"Project {pid} not found (the server keeps projects in memory; reload the example).")
    return e


def _run(pid: str, fn):
    e = _get(pid)
    with e.lock:
        try:
            return fn(e.session)
        except HTTPException:
            raise
        except Exception as ex:  # surface core errors as readable API errors
            raise HTTPException(422, f"{type(ex).__name__}: {ex}")


# ------------------------------------------------------------------ meta
@app.get("/api/health")
def health():
    return {"status": "ok", "version": __version__, "projects_in_memory": len(PROJECTS)}


@app.get("/api/examples")
def list_examples():
    out = []
    for key, ex in EXAMPLES.items():
        out.append(dict(key=key, title=ex["title"], description=ex["description"],
                        available=(examples_dir() / ex["workbook"]).exists()))
    return out


@app.post("/api/examples/{key}/open")
def open_example(key: str):
    ex = EXAMPLES.get(key)
    if ex is None:
        raise HTTPException(404, f"Unknown example '{key}'")
    wb = examples_dir() / ex["workbook"]
    if not wb.exists():
        raise HTTPException(500, f"Example workbook not found at {wb}. Set GROUNDFLOW_EXAMPLES.")
    cfg = ProjectConfig.load(examples_dir() / ex["config"]) if ex.get("config") else ProjectConfig()
    s = Session(cfg)
    s.load(str(wb))
    s.build_sections()
    pid = uuid.uuid4().hex[:12]
    PROJECTS[pid] = Entry(session=s, name=ex["title"])
    return {"id": pid, "name": ex["title"], **S.project_payload(s)}


# ------------------------------------------------------------------ project
@app.get("/api/projects/{pid}")
def get_project(pid: str):
    e = _get(pid)
    return {"id": pid, "name": e.name, **S.project_payload(e.session)}


class ConfigPatch(BaseModel):
    section_ve: Optional[float] = None
    section_panel_ft: Optional[float] = None
    water_table: Optional[dict[str, Any]] = None
    model: Optional[dict[str, Any]] = None
    sensitivity: Optional[dict[str, Any]] = None


@app.patch("/api/projects/{pid}/config")
def patch_config(pid: str, patch: ConfigPatch):
    def fn(s: Session):
        d = s.config.to_dict()
        upd = patch.model_dump(exclude_none=True)
        for k, v in upd.items():
            if isinstance(v, dict):
                d[k] = {**d.get(k, {}), **v}
            else:
                d[k] = v
        if "section_ve" in upd and not (1 <= upd["section_ve"] <= 10):
            raise HTTPException(422, "Vertical exaggeration must be between 1 and 10 for groundwater sections.")
        new = ProjectConfig.from_dict(d)
        changed_wt = new.water_table != s.config.water_table
        changed_model = changed_wt or new.model != s.config.model
        changed_sens = changed_model or new.sensitivity != s.config.sensitivity
        s.config = new
        if changed_wt:
            s.water_table = None
        if changed_model:
            s.model = s.calibration = None
        if changed_sens:
            s.sensitivity = None
        return {"config": s.config.to_dict(), "status": S.status(s)}
    return _run(pid, fn)


@app.get("/api/projects/{pid}/sections")
def get_sections(pid: str):
    def fn(s: Session):
        if not s.sections:
            s.build_sections()
        return S.sections_payload(s)
    return _run(pid, fn)


@app.post("/api/projects/{pid}/water-table")
def run_water_table(pid: str):
    def fn(s: Session):
        s.run_water_table()
        return {**S.water_table_payload(s), "issues": S.project_payload(s)["issues"], "status": S.status(s)}
    return _run(pid, fn)


@app.get("/api/projects/{pid}/water-table")
def get_water_table(pid: str):
    def fn(s: Session):
        if s.water_table is None:
            raise HTTPException(409, "Water table has not been run yet.")
        return S.water_table_payload(s)
    return _run(pid, fn)


@app.post("/api/projects/{pid}/model")
def run_model(pid: str):
    def fn(s: Session):
        if s.water_table is None:
            s.run_water_table()
        s.run_model()
        return {**S.model_payload(s), "status": S.status(s)}
    return _run(pid, fn)


@app.get("/api/projects/{pid}/model")
def get_model(pid: str):
    def fn(s: Session):
        if s.calibration is None:
            raise HTTPException(409, "Model has not been run yet.")
        return S.model_payload(s)
    return _run(pid, fn)


@app.post("/api/projects/{pid}/sensitivity")
def run_sensitivity(pid: str):
    def fn(s: Session):
        if s.calibration is None:
            if s.water_table is None:
                s.run_water_table()
            s.run_model()
        s.run_sensitivity()
        return {**S.sensitivity_payload(s), "status": S.status(s)}
    return _run(pid, fn)


@app.get("/api/projects/{pid}/sensitivity")
def get_sensitivity(pid: str):
    def fn(s: Session):
        if s.sensitivity is None:
            raise HTTPException(409, "Sensitivity has not been run yet.")
        return S.sensitivity_payload(s)
    return _run(pid, fn)


@app.get("/api/projects/{pid}/results.json")
def results(pid: str):
    return _run(pid, lambda s: s.results_dict())


@app.get("/api/projects/{pid}/export.zip")
def export_zip(pid: str):
    """PDF report, figures, results.json and MODFLOW 6 files — rendered by the same
    groundflow_viz library the desktop app uses (optional dependency)."""
    def fn(s: Session):
        try:
            import matplotlib
            matplotlib.use("Agg")
            from groundflow_viz import export_session
        except ImportError:
            raise HTTPException(501, "Report export needs the [viz] extra (matplotlib).")
        tmp = tempfile.mkdtemp(prefix="groundflow_")
        out = os.path.join(tmp, "export")
        export_session(s, out)
        zpath = shutil.make_archive(os.path.join(tmp, f"{s.project.name}_groundflow"), "zip", out)
        return zpath, tmp
    zpath, tmp = _run(pid, fn)
    return FileResponse(zpath, media_type="application/zip", filename=os.path.basename(zpath),
                        background=BackgroundTask(shutil.rmtree, tmp, ignore_errors=True))


@app.delete("/api/projects/{pid}")
def close_project(pid: str):
    PROJECTS.pop(pid, None)
    return {"closed": pid}
