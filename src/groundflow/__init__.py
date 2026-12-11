"""GroundFlow Pro core library.

Pure computation: data loading/validation, cross-section geometry, water-table
kriging, 2D steady-state flow model, calibration, sensitivity and MODFLOW 6
export. No plotting and no UI code lives here, so the same package can back a
desktop app (v1) and a web API (v2).
"""
from .data import Project, Well, LogWell, Interval, Issue
from .io_excel import load_project
from .validate import validate_project
from .config import ProjectConfig, WaterTableOptions, ModelConfig, SensitivityOptions
from .sections import build_section, Section
from .watertable import krige_water_table, WaterTableResult
from .flowmodel import FlowModel, CalibrationResult
from .sensitivity import run_sensitivity, SensitivityResult

__version__ = "0.1.0"
UNITS = "Horizontal coordinates: UTM metres. Elevations, depths, heads: feet. Time: days."

__all__ = [
    "Project", "Well", "LogWell", "Interval", "Issue", "load_project", "validate_project",
    "ProjectConfig", "WaterTableOptions", "ModelConfig", "SensitivityOptions",
    "build_section", "Section", "krige_water_table", "WaterTableResult",
    "FlowModel", "CalibrationResult", "run_sensitivity", "SensitivityResult", "__version__",
]
