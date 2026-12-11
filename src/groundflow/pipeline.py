"""Application service layer: the single entry point that both the desktop
app (v1) and a future web API (v2) call. Holds state for one project and
returns plain results. No UI or plotting code."""
from __future__ import annotations
import json
import os
from dataclasses import dataclass, field
from typing import Callable, Optional

import numpy as np

from .config import ProjectConfig
from .data import Project
from .io_excel import load_project
from .validate import validate_project
from .sections import build_section, Section
from .watertable import krige_water_table, WaterTableResult
from .flowmodel import FlowModel, CalibrationResult, FT3D_TO_AFY, FT3D_TO_CFS
from .sensitivity import run_sensitivity, SensitivityResult
from . import __version__

Progress = Optional[Callable[[int, int], None]]


@dataclass
class Session:
    config: ProjectConfig = field(default_factory=ProjectConfig)
    project: Optional[Project] = None
    issues: list = field(default_factory=list)
    sections: dict = field(default_factory=dict)
    water_table: Optional[WaterTableResult] = None
    model: Optional[FlowModel] = None
    calibration: Optional[CalibrationResult] = None
    sensitivity: Optional[SensitivityResult] = None

    # ---- steps
    def load(self, workbook: str):
        self.config.workbook = os.path.abspath(workbook)
        self.project = load_project(workbook)
        self.issues = validate_project(self.project)
        self.sections = {}
        self.water_table = self.model = self.calibration = self.sensitivity = None
        return self.project.summary()

    def build_sections(self):
        letters = "ABCDEFGHJK"
        self.sections = {n: build_section(self.project, n, letters[i % len(letters)])
                         for i, n in enumerate(self.project.sections)}
        return self.sections

    def run_water_table(self):
        self.water_table = krige_water_table(self.project, self.config.water_table)
        from .data import Issue
        self.issues = [i for i in self.issues if i.where != "water table"]
        for n in self.water_table.notes:
            if n.startswith("Review these wells"):
                self.issues.append(Issue("warning", "water table", n + ". To exclude, tick them under Settings ▸ Exclude wells."))
        self.model = self.calibration = self.sensitivity = None
        return self.water_table.summary()

    def run_model(self):
        if self.water_table is None:
            self.run_water_table()
        self.model = FlowModel(self.project, self.water_table, self.config.model)
        self.calibration = self.model.calibrate()
        self.sensitivity = None
        return self.model_summary()

    def run_sensitivity(self, progress: Progress = None, focus_ids=None):
        if self.calibration is None:
            self.run_model()
        self.sensitivity = run_sensitivity(self.model, self.calibration.solution.params,
                                           self.config.sensitivity, focus_ids=focus_ids, progress=progress)
        return self.sensitivity.to_dict()

    def run_all(self, progress: Progress = None):
        steps = []
        self.build_sections(); steps.append("sections")
        if progress: progress(1, 4)
        self.run_water_table(); steps.append("water table")
        if progress: progress(2, 4)
        self.run_model(); steps.append("model")
        if progress: progress(3, 4)
        self.run_sensitivity(); steps.append("sensitivity")
        if progress: progress(4, 4)
        return steps

    # ---- summaries (JSON-safe; what a web API would return)
    def model_summary(self):
        if not self.calibration:
            return None
        d = self.calibration.to_dict()
        b = d["budget"]
        d["budget_afy"] = dict(recharge=b["recharge"] * FT3D_TO_AFY,
                               rivers={k: v * FT3D_TO_AFY for k, v in b["rivers"].items()},
                               edges={k: v * FT3D_TO_AFY for k, v in b["edges"].items()},
                               closure=b["closure"] * FT3D_TO_AFY)
        d["river_gain_cfs"] = {k: -v * FT3D_TO_CFS for k, v in b["rivers"].items()}
        d["model"] = self.model.to_dict()
        return d

    def results_dict(self):
        return _jsonable(dict(
            groundflow_version=__version__, config=self.config.to_dict(),
            project=self.project.summary() if self.project else None,
            issues=[i.to_dict() for i in self.issues],
            sections={k: s.to_dict() for k, s in self.sections.items()},
            water_table=self.water_table.summary() if self.water_table else None,
            model=self.model_summary(),
            sensitivity=self.sensitivity.to_dict() if self.sensitivity else None))

    def save_results(self, path):
        with open(path, "w") as f:
            json.dump(self.results_dict(), f, indent=1)


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    return o
