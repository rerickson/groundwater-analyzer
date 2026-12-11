"""Reusable Qt widgets."""
from __future__ import annotations
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QColor, QBrush
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget, QTableWidgetItem,
                               QHeaderView, QFormLayout, QDoubleSpinBox, QSpinBox, QCheckBox, QListWidget,
                               QListWidgetItem, QGroupBox, QPushButton, QComboBox, QScrollArea, QAbstractItemView)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT


class FigureView(QWidget):
    """Hosts a matplotlib Figure with pan/zoom/save toolbar, scrollable for tall figures."""

    def __init__(self, placeholder="Run the analysis to see results here.", parent=None):
        super().__init__(parent)
        self._lay = QVBoxLayout(self); self._lay.setContentsMargins(0, 0, 0, 0)
        self.top = QHBoxLayout(); self._lay.addLayout(self.top)
        self.msg = QLabel(placeholder); self.msg.setAlignment(Qt.AlignCenter)
        self.msg.setStyleSheet("color:#777; font-size:14px;")
        self._lay.addWidget(self.msg, 1)
        self.canvas = self.toolbar = self.scroll = None

    def set_figure(self, fig, fit_width=True):
        for w in (self.toolbar, self.scroll):
            if w is not None:
                w.setParent(None); w.deleteLater()
        self.msg.hide()
        self.fig = fig
        self._size_in = tuple(fig.get_size_inches())
        self.canvas = FigureCanvasQTAgg(fig)
        self.toolbar = NavigationToolbar2QT(self.canvas, self)
        self.scroll = QScrollArea(); self.scroll.setWidgetResizable(False); self.scroll.setWidget(self.canvas)
        self.scroll.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self._lay.addWidget(self.toolbar); self._lay.addWidget(self.scroll, 1)
        self._fit()
        QTimer.singleShot(0, self._fit)

    def _fit(self):
        """Scale the figure to the view width, preserving its layout (fonts scale with it)."""
        if self.canvas is None:
            return
        w_in, h_in = self._size_in
        vw = self.scroll.viewport().width()
        avail = max(400, (vw if vw > 50 else self.width()) - 6)
        dpi = max(40.0, avail / w_in)
        ratio = self.canvas.devicePixelRatioF() or 1.0
        self.fig.set_dpi(dpi * ratio)
        self.canvas.setFixedSize(int(w_in * dpi), int(h_in * dpi))
        self.fig.set_size_inches(w_in, h_in, forward=False)
        self.canvas.draw_idle()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        QTimer.singleShot(0, self._fit)

    def showEvent(self, e):
        super().showEvent(e)
        QTimer.singleShot(0, self._fit)

    def clear(self, message=None):
        for w in (self.toolbar, self.scroll):
            if w is not None:
                w.setParent(None); w.deleteLater()
        self.canvas = self.toolbar = self.scroll = None
        if message:
            self.msg.setText(message)
        self.msg.show()


SEV_COLORS = {"error": "#fde2e1", "warning": "#fff4d6", "info": "#ffffff"}


class IssuesTable(QTableWidget):
    def __init__(self):
        super().__init__(0, 3)
        self.setHorizontalHeaderLabels(["Severity", "Where", "Message"])
        self.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.verticalHeader().setVisible(False)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setWordWrap(True)

    def set_issues(self, issues):
        order = {"error": 0, "warning": 1, "info": 2}
        issues = sorted(issues, key=lambda i: order.get(i.severity, 3))
        self.setRowCount(len(issues))
        for r, i in enumerate(issues):
            for c, v in enumerate((i.severity.upper(), i.where, i.message)):
                it = QTableWidgetItem(v); it.setBackground(QBrush(QColor(SEV_COLORS.get(i.severity, "#fff"))))
                it.setToolTip(i.message)
                self.setItem(r, c, it)
        self.resizeRowsToContents()


class WellsTable(QTableWidget):
    COLS = ["ID", "Type", "UTM X (m)", "UTM Y (m)", "Ground (ft)", "Depth (ft)", "WL depth (ft)",
            "Head (ft)", "WL year", "K (ft/d)", "Screen (ft)"]

    def __init__(self):
        super().__init__(0, len(self.COLS))
        self.setHorizontalHeaderLabels(self.COLS)
        self.verticalHeader().setVisible(False)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setSortingEnabled(True)

    def set_project(self, project):
        self.setSortingEnabled(False)
        ws = list(project.wells.values())
        self.setRowCount(len(ws))
        f = lambda v, d=1: "" if v is None else (f"{v:,.{d}f}" if isinstance(v, float) else str(v))
        for r, w in enumerate(ws):
            vals = [w.id, w.kind, f(w.x, 0), f(w.y, 0), f(w.ground_elev), f(w.depth), f(w.water_level_depth),
                    f(w.head), f(w.water_level_year), f(w.k), f"{w.screen[0]:g}–{w.screen[1]:g}" if w.screen else ""]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c >= 2:
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.setItem(r, c, it)
        self.resizeColumnsToContents()
        self.setSortingEnabled(True)


class SettingsPanel(QScrollArea):
    """Edits the hydrogeologist's choices in ProjectConfig."""
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True)
        body = QWidget(); self.setWidget(body)
        lay = QVBoxLayout(body)

        g1 = QGroupBox("Cross sections"); f1 = QFormLayout(g1)
        self.ve = QDoubleSpinBox(); self.ve.setRange(1, 10); self.ve.setDecimals(1); self.ve.setSuffix(" ×")
        self.ve.setToolTip("Vertical exaggeration. Groundwater sections should not exceed 10×.")
        self.panel = QSpinBox(); self.panel.setRange(2000, 100000); self.panel.setSingleStep(500); self.panel.setSuffix(" ft")
        f1.addRow("Vertical exaggeration", self.ve); f1.addRow("Panel length", self.panel)

        g2 = QGroupBox("Water table"); f2 = QFormLayout(g2)
        self.interval = QDoubleSpinBox(); self.interval.setRange(1, 100); self.interval.setSuffix(" ft")
        self.outlier = QDoubleSpinBox(); self.outlier.setRange(1, 100); self.outlier.setSuffix(" ft")
        self.streams = QCheckBox("Use stream points as control")
        self.exclude = QListWidget(); self.exclude.setMinimumHeight(140)
        self.exclude.setToolTip("Checked wells are excluded from contouring and model calibration.")
        f2.addRow("Contour interval", self.interval); f2.addRow("Outlier threshold", self.outlier)
        f2.addRow(self.streams); f2.addRow(QLabel("Exclude wells:")); f2.addRow(self.exclude)

        g3 = QGroupBox("Flow model"); f3 = QFormLayout(g3)
        self.recharge = QDoubleSpinBox(); self.recharge.setRange(0, 100); self.recharge.setSuffix(" in/yr")
        self.thick = QDoubleSpinBox(); self.thick.setRange(1, 2000); self.thick.setSuffix(" ft")
        self.cell = QDoubleSpinBox(); self.cell.setRange(25, 2000); self.cell.setDecimals(0); self.cell.setSuffix(" m")
        self.headsd = QDoubleSpinBox(); self.headsd.setRange(0.5, 100); self.headsd.setSuffix(" ft")
        self.kzone = QCheckBox("Two K zones split at easting")
        self.kval = QDoubleSpinBox(); self.kval.setRange(0, 1e7); self.kval.setDecimals(0); self.kval.setSuffix(" m")
        self.calib = QCheckBox("Calibrate K and river conductance")
        f3.addRow("Recharge", self.recharge); f3.addRow("Saturated thickness", self.thick)
        f3.addRow("Cell size", self.cell); f3.addRow("Head uncertainty (σ)", self.headsd)
        f3.addRow(self.kzone); f3.addRow("Split easting", self.kval); f3.addRow(self.calib)
        self.rivers = QLabel(""); self.rivers.setWordWrap(True); self.rivers.setStyleSheet("color:#555")
        f3.addRow("Rivers", self.rivers)

        for g in (g1, g2, g3):
            lay.addWidget(g)
        lay.addStretch(1)
        for w in (self.ve, self.panel, self.interval, self.outlier, self.recharge, self.thick, self.cell, self.headsd, self.kval):
            w.valueChanged.connect(self.changed)
        for w in (self.streams, self.kzone, self.calib):
            w.toggled.connect(self.changed)
        self.exclude.itemChanged.connect(self.changed)

    def load(self, cfg, project=None):
        self.blockSignals(True)
        self.ve.setValue(cfg.section_ve); self.panel.setValue(int(cfg.section_panel_ft))
        wt, m = cfg.water_table, cfg.model
        self.interval.setValue(wt.contour_interval_ft); self.outlier.setValue(wt.outlier_ft); self.streams.setChecked(wt.use_stream_points)
        self.recharge.setValue(m.recharge_in_yr); self.thick.setValue(m.thickness_ft); self.cell.setValue(m.cell_m)
        self.headsd.setValue(m.head_sd_ft); self.kzone.setChecked(bool(m.k_split)); self.calib.setChecked(m.calibrate)
        self.kval.setValue(m.k_split["value"] if m.k_split else 0)
        self.rivers.setText("; ".join(f"{r.name}: {' → '.join(r.points)}" for r in m.rivers) or "none (edit project file)")
        self.exclude.clear()
        if project:
            for w in project.wells.values():
                if w.kind == "well" and w.head is not None:
                    it = QListWidgetItem(w.id); it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
                    it.setCheckState(Qt.Checked if w.id in wt.exclude else Qt.Unchecked)
                    self.exclude.addItem(it)
        self.blockSignals(False)

    def apply(self, cfg):
        cfg.section_ve = self.ve.value(); cfg.section_panel_ft = float(self.panel.value())
        wt, m = cfg.water_table, cfg.model
        wt.contour_interval_ft = self.interval.value(); wt.outlier_ft = self.outlier.value(); wt.use_stream_points = self.streams.isChecked()
        wt.exclude = [self.exclude.item(i).text() for i in range(self.exclude.count())
                      if self.exclude.item(i).checkState() == Qt.Checked]
        m.recharge_in_yr = self.recharge.value(); m.thickness_ft = self.thick.value(); m.cell_m = self.cell.value()
        m.head_sd_ft = self.headsd.value(); m.calibrate = self.calib.isChecked()
        m.k_split = {"axis": "x", "value": self.kval.value()} if self.kzone.isChecked() else None
        return cfg
