"""Lithology vocabulary: maps driller's descriptions to unit codes.

Unit order (top to bottom) is used when interpolating contacts between wells.
Display colours live in groundflow_viz, not here.
"""
from __future__ import annotations
import re

UNITS = {
    "FILL": "Fill",
    "FINE": "Silt and clay / clay (fine-grained cap)",
    "CRS": "Coarse gravel (surficial)",
    "CEM": "Cemented outwash (gravel & sand)",
    "OUT": "Outwash gravel & sand (principal aquifer)",
    "BEDROCK": "Bedrock (shale, sandstone, basalt)",
    "UNK": "Unclassified",
}
STRAT_ORDER = ["FILL", "FINE", "CRS", "CEM", "OUT"]   # cap units above the aquifer
AQUIFER = "OUT"

MARKERS = {"SWL": "swl", "WATER": "water"}


def normalize(desc: str) -> str:
    """Return a unit code, or 'SWL'/'WATER' marker codes."""
    d = re.sub(r"[^a-z ]", "", (desc or "").lower()).strip()
    if d in ("swl", "static water level", "water level"):
        return "SWL"
    if d in ("water", "river", "stream", "lake"):
        return "WATER"
    if "cem" in d:
        return "CEM"
    if d in ("outwash",) or ("gravel" in d and "sand" in d and "clay" not in d):
        return "OUT"
    if "crs" in d or "coarse" in d or d == "gravel":
        return "CRS"
    if any(t in d for t in ("clay", "silt", "till", "hardpan")):
        return "FINE"
    if "fill" in d or "topsoil" in d:
        return "FILL"
    if any(t in d for t in ("shale", "sandstone", "basalt", "bedrock", "siltstone")):
        return "BEDROCK"
    if "sand" in d:
        return "OUT"
    return "UNK"
