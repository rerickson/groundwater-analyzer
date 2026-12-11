"""Plain data containers. Units: x/y UTM metres; elevations/depths feet."""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import Optional

FT_PER_M = 3.28084


@dataclass
class Interval:
    top: float          # depth below ground, ft
    bottom: float       # depth below ground, ft
    unit: str           # normalized unit code (see lithology.py)
    raw: str = ""       # original description


@dataclass
class Well:
    id: str
    x: float                       # UTM easting, m
    y: float                       # UTM northing, m
    ground_elev: Optional[float]   # ft MSL
    depth: Optional[float] = None  # ft
    owner: str = ""
    water_level_depth: Optional[float] = None  # ft below ground
    water_level_date: Optional[str] = None      # ISO date or year string
    water_level_year: Optional[int] = None
    k: Optional[float] = None      # horizontal K, ft/d
    screen: Optional[tuple] = None  # (top, bottom) depth ft
    open_end: bool = False
    remarks: str = ""
    kind: str = "well"             # "well" | "stream"

    @property
    def head(self) -> Optional[float]:
        if self.kind == "stream":
            return self.ground_elev
        if self.ground_elev is None or self.water_level_depth is None:
            return None
        return self.ground_elev - self.water_level_depth


@dataclass
class LogWell:
    """A well as it appears on a section/lithology sheet."""
    id: str
    x: float
    y: float
    ground_elev: float
    intervals: list = field(default_factory=list)   # list[Interval]
    swl_depth: Optional[float] = None
    is_water: bool = False   # stream/river point on the section line

    @property
    def total_depth(self) -> float:
        return self.intervals[-1].bottom if self.intervals else 0.0


@dataclass
class Issue:
    severity: str   # "error" | "warning" | "info"
    where: str      # sheet / well id
    message: str

    def to_dict(self):
        return asdict(self)


@dataclass
class Project:
    name: str
    source_path: str
    wells: dict = field(default_factory=dict)       # id -> Well
    sections: dict = field(default_factory=dict)    # name -> list[LogWell]
    issues: list = field(default_factory=list)      # load-time issues

    def wells_with_heads(self, include_streams=False):
        out = []
        for w in self.wells.values():
            if w.kind == "stream" and not include_streams:
                continue
            if w.head is not None:
                out.append(w)
        return out

    def summary(self) -> dict:
        ws = [w for w in self.wells.values() if w.kind == "well"]
        return dict(
            name=self.name,
            wells=len(ws),
            stream_points=sum(w.kind == "stream" for w in self.wells.values()),
            with_water_level=sum(w.head is not None for w in ws),
            with_k=sum(w.k is not None for w in ws),
            sections={k: len(v) for k, v in self.sections.items()},
        )
