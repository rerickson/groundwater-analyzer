"""Project settings (serializable to JSON). Defaults are generic; a project
file stores the hydrogeologist's choices so runs are reproducible."""
from __future__ import annotations
import json
from dataclasses import dataclass, field, asdict
from typing import Optional


@dataclass
class WaterTableOptions:
    exclude: list = field(default_factory=list)       # well IDs not used for contouring
    use_stream_points: bool = False
    variogram: str = "spherical"
    drift: bool = True                                # linear regional drift (universal kriging)
    cell_m: float = 100.0
    buffer_km: float = 0.8                             # contour clip distance beyond data hull
    outlier_ft: float = 15.0
    contour_interval_ft: float = 10.0


@dataclass
class RiverDef:
    name: str
    points: list            # list of point IDs (with elevations) defining the trace, upstream first
    conductance: float = 4.0e4   # ft2/d per cell (prior)
    bed_depth_ft: float = 5.0


@dataclass
class ModelConfig:
    cell_m: float = 250.0
    bounds: Optional[list] = None          # [xmin, xmax, ymin, ymax] m; None = data extent + margin
    margin_m: float = 500.0
    chd_edges: Optional[list] = None       # e.g. ["W","E"]; None = auto from regional gradient
    recharge_in_yr: float = 20.0
    thickness_ft: float = 100.0
    k_split: Optional[dict] = None         # {"axis": "x", "value": 492000}; None = single zone
    rivers: list = field(default_factory=list)   # list[RiverDef]
    head_sd_ft: float = 12.0               # observation weight
    k_prior_sd_ln: float = 1.0
    cond_prior_sd_ln: float = 1.5
    calibrate: bool = True


@dataclass
class SensitivityOptions:
    multiplier_lo: float = 0.5
    multiplier_hi: float = 1.5
    boundary_shift_ft: float = 10.0
    stage_shift_ft: float = 5.0
    zone_shift_m: float = 2000.0


@dataclass
class ProjectConfig:
    workbook: str = ""
    section_ve: float = 10.0
    section_panel_ft: float = 16500.0
    water_table: WaterTableOptions = field(default_factory=WaterTableOptions)
    model: ModelConfig = field(default_factory=ModelConfig)
    sensitivity: SensitivityOptions = field(default_factory=SensitivityOptions)

    def to_dict(self):
        return asdict(self)

    def save(self, path):
        with open(path, "w") as f:
            json.dump(self.to_dict(), f, indent=2)

    @classmethod
    def from_dict(cls, d):
        d = dict(d)
        wt = WaterTableOptions(**d.pop("water_table", {}))
        md = dict(d.pop("model", {}))
        rivers = [RiverDef(**r) for r in md.pop("rivers", [])]
        mc = ModelConfig(rivers=rivers, **md)
        so = SensitivityOptions(**d.pop("sensitivity", {}))
        return cls(water_table=wt, model=mc, sensitivity=so, **d)

    @classmethod
    def load(cls, path):
        with open(path) as f:
            return cls.from_dict(json.load(f))
