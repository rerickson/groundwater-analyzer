"""Display styling only (colours, hatches). Units/semantics come from groundflow."""
UNIT_STYLE = {
    "FILL": dict(color="#BDBDBD", hatch="xx"),
    "FINE": dict(color="#8D9A6B", hatch="---"),
    "CRS": dict(color="#E8A25A", hatch="oo"),
    "CEM": dict(color="#C98B5B", hatch=".."),
    "OUT": dict(color="#F3DC8B", hatch=""),
    "BEDROCK": dict(color="#9E9AC8", hatch="++"),
    "UNK": dict(color="#E0E0E0", hatch=""),
}
WATER = "#1f5fbf"
SCREEN = "#c0392b"
CONTOUR = "#1b3a6b"
FLOW = "#c0392b"
ERAS = [(1900, 1985, "#7b3294", "before 1985"), (1985, 1995, "#e66101", "1985–1994"),
        (1995, 2003, "#1a9641", "1995–2002"), (2003, 2100, "#0571b0", "2003 and later")]
POS = "#d7301f"
NEG = "#2c7bb6"


def era_color(year):
    if year is None:
        return "#999999", "date unknown"
    for lo, hi, c, lab in ERAS:
        if lo <= year < hi:
            return c, lab
    return "#999999", "date unknown"


def clean_axes(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
