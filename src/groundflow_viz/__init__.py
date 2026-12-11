"""GroundFlow Pro display layer: Matplotlib figures built from groundflow results.

Uses matplotlib.figure.Figure directly (no pyplot), so figures embed in Qt,
render to PDF/PNG, or could be swapped for web charts in v2.
"""
from .section_plot import figure_section, draw_panel
from .map_plot import figure_location_map, figure_water_table, draw_water_table
from .model_plot import figure_model, figure_sensitivity, draw_heads
from .report import export_session, all_figures

__all__ = ["figure_section", "draw_panel", "figure_location_map", "figure_water_table", "draw_water_table",
           "figure_model", "figure_sensitivity", "draw_heads", "export_session", "all_figures"]
