# Input workbook template

GroundFlow Pro reads an Excel workbook (`.xlsx`). Columns are found by **header text**, so column order does not matter and the header row can be anywhere in the first 6 rows. Units: coordinates in **UTM metres**; elevations, depths and water levels in **feet**; K in **ft/d**.

## Sheet `Well Data` (required)

| Header (any of) | Required | Meaning |
|---|---|---|
| `ID` | yes | Unique well name |
| `UTM X(m)` | yes | Easting, m |
| `UTM Y(m)` | yes | Northing, m |
| `Elev. (ft, MSL)` / `Elevation` | recommended | Ground elevation, ft |
| `Depth (ft)` | | Total depth, ft |
| `WL (ft)` | for water-table work | Static water level, ft below ground. `?` or blank = missing |
| `Date` | recommended | Date of the water level (date cell, or text containing a year) |
| `Remarks` | | Screen interval parsed from text like `Screened 78-99`, `Perf 20-35`, `OE` (open-ended) |
| `K (ft/d)` | | Hydraulic conductivity from a pumping/specific-capacity test |
| `Owner` | | Shown in tables |

## Sheet `Well Coord` (optional)

`ID`, `UTM X(m)`, `UTM Y(m)` for every point, including **stream/river points** that are not wells (e.g. `MainR`, `EastCk`).

## Section / lithology sheets (one per cross-section line)

Any sheet with headers `ID#`, `Top`, `Bottom`, `Elevation`, `Data` (RockWorks-style). Each sheet becomes one cross section; wells are re-ordered by position along the line automatically.

| Column | Meaning |
|---|---|
| `ID#` | Well ID (matched to `Well Data`; an unambiguous abbreviation such as `W05` → `W05 Club` is accepted) |
| `Top`, `Bottom` | Interval depths, ft below ground |
| `Elevation` | Ground elevation, ft |
| `Data` | Lithology text. Recognised: cemented outwash, outwash / sand and gravel, coarse gravel, silt / clay / till, fill, shale / sandstone / basalt. `SWL` rows mark the static water level; a `Water` row marks a stream point on the line |
| `Easting`, `Northing` | Optional, feet; only used if the well has no coordinates elsewhere |

## Project file (`*.gfp.json`)

Saved from **File ▸ Save Project**. Stores the hydrogeologist's choices so a run is reproducible: excluded wells, vertical exaggeration, recharge, thickness, model grid and bounds, K zones, rivers (as a list of point IDs from upstream to downstream, using their elevations as stage), calibration weights and sensitivity ranges. See `examples/sample.gfp.json`.

Rivers are currently defined only in the project file (UI editor is planned).
