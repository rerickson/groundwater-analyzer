"""GroundFlow Pro desktop main window (PySide6).

The window only orchestrates: it edits ProjectConfig, calls Session (the core
service layer) in background workers, and shows figures from groundflow_viz.
"""
from __future__ import annotations
import os
import sys

from PySide6.QtCore import Qt, QThreadPool, QSettings, QUrl
from PySide6.QtGui import QAction, QKeySequence, QDesktopServices, QIcon
from PySide6.QtWidgets import (QMainWindow, QTabWidget, QDockWidget, QFileDialog, QMessageBox, QProgressBar,
                               QPlainTextEdit, QWidget, QVBoxLayout, QHBoxLayout, QComboBox, QLabel, QToolBar,
                               QApplication)

from groundflow import __version__
from groundflow.config import ProjectConfig
from groundflow.pipeline import Session
import groundflow_viz as viz

from .widgets import FigureView, IssuesTable, WellsTable, SettingsPanel
from .workers import StepWorker

APP = "GroundFlow Pro"


class MainWindow(QMainWindow):
    def __init__(self, interactive: bool = True):
        super().__init__()
        self.interactive = interactive      # False in automated tests: never open modal dialogs
        self.last_error = None
        self.setWindowTitle(f"{APP} {__version__} — proof of concept")
        self.resize(1500, 950)
        self.session = Session()
        self.pool = QThreadPool.globalInstance()
        self.settings = QSettings(APP, APP)
        self.project_file = None
        self._busy = False
        self._build_ui()
        self._set_enabled()

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        # central tabs
        self.tabs = QTabWidget(); self.setCentralWidget(self.tabs)
        self.map_view = FigureView("Open a workbook (File ▸ Open Workbook) to start.")
        sec_page = QWidget(); sl = QVBoxLayout(sec_page)
        bar = QHBoxLayout(); bar.addWidget(QLabel("Section:")); self.section_combo = QComboBox(); bar.addWidget(self.section_combo); bar.addStretch(1)
        sl.addLayout(bar); self.section_view = FigureView("No sections yet."); sl.addWidget(self.section_view, 1)
        self.section_combo.currentTextChanged.connect(self._show_section)
        self.wt_view = FigureView("Run ▸ Water Table to contour the water levels.")
        self.model_view = FigureView("Run ▸ Flow Model to build and calibrate the model.")
        self.sens_view = FigureView("Run ▸ Sensitivity to rank model parameters.")
        self.log = QPlainTextEdit(); self.log.setReadOnly(True)
        for w, t in ((self.map_view, "Map"), (sec_page, "Cross sections"), (self.wt_view, "Water table"),
                     (self.model_view, "Flow model"), (self.sens_view, "Sensitivity"), (self.log, "Log")):
            self.tabs.addTab(w, t)

        # docks
        self.wells = WellsTable(); self.issues = IssuesTable()
        data_tabs = QTabWidget(); data_tabs.addTab(self.issues, "Data checks"); data_tabs.addTab(self.wells, "Wells")
        d1 = QDockWidget("Data", self); d1.setObjectName("data"); d1.setWidget(data_tabs)
        self.addDockWidget(Qt.BottomDockWidgetArea, d1)
        self.settings_panel = SettingsPanel(); self.settings_panel.changed.connect(self._settings_changed)
        d2 = QDockWidget("Settings", self); d2.setObjectName("settings"); d2.setWidget(self.settings_panel)
        d2.setMinimumWidth(320)
        self.addDockWidget(Qt.RightDockWidgetArea, d2)
        self.docks = (d1, d2)
        self.resizeDocks([d1], [190], Qt.Vertical)
        self.resizeDocks([d2], [330], Qt.Horizontal)

        # actions
        A = lambda text, slot, key=None, tip="": self._action(text, slot, key, tip)
        self.a_open = A("Open Workbook…", self.open_workbook, QKeySequence.Open, "Load well data from an Excel workbook")
        self.a_open_proj = A("Open Project…", self.open_project, "Ctrl+Shift+O", "Load a saved .gfp.json project")
        self.a_save_proj = A("Save Project…", self.save_project, QKeySequence.Save, "Save settings to a .gfp.json project file")
        self.a_export = A("Export Results…", self.export_results, "Ctrl+E", "Write PDF report, figures, results JSON and MODFLOW 6 files")
        self.a_quit = A("Exit", self.close, QKeySequence.Quit)
        self.a_all = A("Run All", self.run_all, "F5", "Sections, water table, flow model and sensitivity")
        self.a_sec = A("Cross Sections", self.run_sections)
        self.a_wt = A("Water Table", self.run_water_table)
        self.a_model = A("Flow Model", self.run_model)
        self.a_sens = A("Sensitivity", self.run_sensitivity)
        self.a_about = A("About", self.about)

        mb = self.menuBar()
        m = mb.addMenu("&File")
        for a in (self.a_open, self.a_open_proj, self.a_save_proj, None, self.a_export, None, self.a_quit):
            m.addSeparator() if a is None else m.addAction(a)
        m = mb.addMenu("&Run")
        for a in (self.a_all, None, self.a_sec, self.a_wt, self.a_model, self.a_sens):
            m.addSeparator() if a is None else m.addAction(a)
        m = mb.addMenu("&View")
        for d in self.docks:
            m.addAction(d.toggleViewAction())
        mb.addMenu("&Help").addAction(self.a_about)

        tb = QToolBar("Main"); tb.setObjectName("main"); tb.setMovable(False); self.addToolBar(tb)
        for a in (self.a_open, self.a_save_proj, None, self.a_all, self.a_sec, self.a_wt, self.a_model, self.a_sens, None, self.a_export):
            tb.addSeparator() if a is None else tb.addAction(a)

        self.progress = QProgressBar(); self.progress.setMaximumWidth(220); self.progress.hide()
        self.statusBar().addPermanentWidget(self.progress)
        self.statusBar().showMessage("Ready")

    def _action(self, text, slot, key=None, tip=""):
        a = QAction(text, self)
        if key is not None:
            a.setShortcut(QKeySequence(key))
        if tip:
            a.setStatusTip(tip); a.setToolTip(tip)
        a.triggered.connect(slot)
        return a

    def _set_enabled(self):
        loaded = self.session.project is not None
        for a in (self.a_save_proj, self.a_all, self.a_sec, self.a_wt, self.a_model, self.a_sens):
            a.setEnabled(loaded and not self._busy)
        self.a_export.setEnabled(loaded and not self._busy and self.session.water_table is not None)
        for a in (self.a_open, self.a_open_proj):
            a.setEnabled(not self._busy)

    def logmsg(self, text):
        self.log.appendPlainText(text)

    # ------------------------------------------------------------- file ops
    def open_workbook(self, path=None):
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, "Open well-data workbook", self.settings.value("lastdir", ""),
                                                  "Excel workbooks (*.xlsx *.xlsm)")
        if not path:
            return
        self.settings.setValue("lastdir", os.path.dirname(path))
        cand = os.path.splitext(path)[0] + ".gfp.json"
        if self.project_file is None and os.path.exists(cand):
            self.session.config = ProjectConfig.load(cand); self.project_file = cand
            self.logmsg(f"Loaded settings from {cand}")
        self._run("load", self.session.load, path)

    def open_project(self, path=None):
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, "Open GroundFlow Pro project", self.settings.value("lastdir", ""),
                                                  "GroundFlow Pro project (*.gfp.json *.json)")
        if not path:
            return
        cfg = ProjectConfig.load(path)
        wb = cfg.workbook if os.path.isabs(cfg.workbook) else os.path.join(os.path.dirname(path), cfg.workbook)
        if not os.path.exists(wb):
            wb, _ = QFileDialog.getOpenFileName(self, f"Locate workbook ({os.path.basename(cfg.workbook)})",
                                                os.path.dirname(path), "Excel workbooks (*.xlsx *.xlsm)")
            if not wb:
                return
        self.session.config = cfg; self.project_file = path
        self.logmsg(f"Opened project {path}")
        self._run("load", self.session.load, wb)

    def save_project(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save project", self.project_file or
                                              os.path.splitext(self.session.config.workbook)[0] + ".gfp.json",
                                              "GroundFlow Pro project (*.gfp.json)")
        if path:
            self.settings_panel.apply(self.session.config)
            self.session.config.save(path); self.project_file = path
            self.statusBar().showMessage(f"Saved {path}", 5000)

    def export_results(self, folder=None):
        if not folder:
            folder = QFileDialog.getExistingDirectory(self, "Export results to folder", self.settings.value("lastdir", ""))
        if folder:
            self._run("export", viz.export_session, self.session, folder)

    # ------------------------------------------------------------- run steps
    def _apply_settings(self):
        self.settings_panel.apply(self.session.config)

    def run_sections(self):
        self._apply_settings(); self._run("sections", self.session.build_sections)

    def run_water_table(self):
        self._apply_settings(); self._run("water_table", self.session.run_water_table)

    def run_model(self):
        self._apply_settings()
        if self.session.water_table is None:
            self._run("water_table", self.session.run_water_table, then=self.run_model)
        else:
            self._run("model", self.session.run_model)

    def run_sensitivity(self):
        self._apply_settings(); self._run("sensitivity", self.session.run_sensitivity)

    def run_all(self):
        self._apply_settings(); self._run("all", self.session.run_all)

    def _run(self, step, fn, *args, then=None):
        if self._busy:
            return
        self._busy = True; self._set_enabled()
        self.progress.setRange(0, 0); self.progress.show()
        self.statusBar().showMessage(f"Running {step.replace('_', ' ')}…")
        self.logmsg(f"▶ {step}")
        w = StepWorker(step, fn, *args)
        w.signals.progress.connect(lambda i, n: (self.progress.setRange(0, n), self.progress.setValue(i)))
        w.signals.finished.connect(lambda s, r: self._done(s, r, then))
        w.signals.failed.connect(self._failed)
        self._last_worker = w
        self.pool.start(w)

    def _failed(self, step, msg):
        self._busy = False; self._set_enabled(); self.progress.hide()
        self.logmsg(f"✖ {step} failed:\n{msg}")
        self.statusBar().showMessage(f"{step} failed", 8000)
        self.last_error = msg
        if self.interactive:
            QMessageBox.warning(self, f"{step} failed", msg.split("\n\n")[0])

    def _done(self, step, result, then=None):
        self._busy = False; self.progress.hide()
        s = self.session
        try:
            if step == "load":
                self.setWindowTitle(f"{APP} — {s.project.name}")
                self.wells.set_project(s.project); self.issues.set_issues(s.issues)
                self.settings_panel.load(s.config, s.project)
                self.logmsg(f"Loaded {result}")
                s.build_sections(); self._render_sections()
                self.tabs.setCurrentWidget(self.map_view)
            elif step == "sections":
                self._render_sections()
            elif step == "water_table":
                self.issues.set_issues(s.issues); self._render_wt(); self.tabs.setCurrentWidget(self.wt_view)
                self.model_view.clear("Water table changed — rerun the flow model."); self.sens_view.clear("Rerun sensitivity.")
            elif step == "model":
                self._render_model(); self.tabs.setCurrentWidget(self.model_view)
                self.sens_view.clear("Model changed — rerun sensitivity.")
            elif step == "sensitivity":
                self._render_sens(); self.tabs.setCurrentWidget(self.sens_view)
            elif step == "all":
                self.issues.set_issues(s.issues); self._render_sections(); self._render_wt(); self._render_model(); self._render_sens()
                self.tabs.setCurrentWidget(self.model_view)
            elif step == "export":
                self.logmsg("Exported:\n  " + "\n  ".join(result))
                folder = os.path.dirname(result[0])
                if self.interactive and QMessageBox.question(self, "Export complete", f"Wrote {len(result)} files to\n{folder}\n\nOpen the folder?") \
                        == QMessageBox.Yes:
                    QDesktopServices.openUrl(QUrl.fromLocalFile(folder))
            self.statusBar().showMessage(f"{step.replace('_', ' ').capitalize()} done", 5000)
            self.logmsg(f"✔ {step}")
        finally:
            self._set_enabled()
        if then:
            then()

    # ------------------------------------------------------------- rendering
    def _render_sections(self):
        s = self.session
        self.map_view.set_figure(viz.figure_location_map(s.project, s.sections))
        cur = self.section_combo.currentText()
        self.section_combo.blockSignals(True); self.section_combo.clear()
        for name, sec in s.sections.items():
            self.section_combo.addItem(name)
        self.section_combo.blockSignals(False)
        if s.sections:
            self.section_combo.setCurrentText(cur if cur in s.sections else next(iter(s.sections)))
            self._show_section(self.section_combo.currentText())

    def _show_section(self, name):
        sec = self.session.sections.get(name)
        if sec:
            c = self.session.config
            self.section_view.set_figure(viz.figure_section(sec, ve=c.section_ve, panel_ft=c.section_panel_ft))

    def _render_wt(self):
        s = self.session
        if s.water_table:
            self.wt_view.set_figure(viz.figure_water_table(s.project, s.water_table, s.config.water_table.contour_interval_ft))
            sm = s.water_table.summary()
            self.logmsg(f"Water table: {sm['n_used']} wells, LOO RMSE {sm['loo_rmse_ft']:.1f} ft, gradient "
                        f"{sm['gradient_ft_per_1000ft']:.1f} ft/1000 ft toward {sm['flow_azimuth_deg']:.0f}°")

    def _render_model(self):
        s = self.session
        if s.calibration:
            self.model_view.set_figure(viz.figure_model(s.model, s.calibration))
            st = s.calibration.stats
            self.logmsg(f"Model: RMSE {st['rmse_ft']:.1f} ft ({st['rmse_pct_range']:.1f}% of range), "
                        f"closure {s.calibration.solution.budget['closure']:.2g} ft3/d")

    def _render_sens(self):
        s = self.session
        if s.sensitivity:
            self.sens_view.set_figure(viz.figure_sensitivity(s.sensitivity))
            self.logmsg(f"Most sensitive (CSS): {s.sensitivity.most_sensitive()}")
            for n in s.sensitivity.notes:
                self.logmsg("  • " + n)

    def _settings_changed(self):
        if self.session.project:
            self.statusBar().showMessage("Settings changed — rerun to update results.")

    def about(self):
        QMessageBox.about(self, f"About {APP}",
                          f"<b>{APP} {__version__}</b> (proof of concept)<br><br>"
                          "Well data → cross sections, water-table maps, calibrated MODFLOW-compatible "
                          "flow model and sensitivity analysis.<br><br>Screening-level tool; results must be "
                          "reviewed by a qualified hydrogeologist.<br><br>"
                          "Open source under the Apache License 2.0. Provided \"as is\", without warranty. "
                          "Third-party licenses: THIRD_PARTY_NOTICES.md in the install folder.<br><br>"
                          "Python " + sys.version.split()[0])
