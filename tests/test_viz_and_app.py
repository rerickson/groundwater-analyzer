"""Display layer + desktop app smoke tests (run headless: QT_QPA_PLATFORM=offscreen)."""
import os
import time
import pytest

from conftest import CONFIG, ROOT


def test_export_session(session, tmp_path):
    import matplotlib
    matplotlib.use("Agg")
    from groundflow_viz import export_session
    if session.sensitivity is None:
        session.run_sensitivity()
    files = export_session(session, str(tmp_path))
    names = {os.path.basename(f) for f in files}
    assert {"Sample_Wells_report.pdf", "water_table.png", "flow_model.png", "sensitivity.png",
            "section_WE.png", "section_NS.png", "results.json", "MODFLOW6.zip"} <= names
    assert os.path.getsize(tmp_path / "Sample_Wells_report.pdf") > 100_000


def test_cli_check(capsys):
    from groundflow_app.cli import main
    rc = main(["check", os.path.join(ROOT, "examples", "Sample_Wells.xlsx")])
    out = capsys.readouterr().out
    assert rc == 0 and "W05 Club" in out


@pytest.mark.gui
def test_gui_full_workflow(qtbot, tmp_path):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from groundflow_app.main_window import MainWindow
    w = MainWindow(interactive=False); qtbot.addWidget(w); w.show()
    w.open_project(CONFIG)
    qtbot.waitUntil(lambda: bool(not w._busy and (w.session.project is not None or w.last_error)), timeout=60000)
    assert w.last_error is None, w.last_error
    assert w.wells.rowCount() == 38   # 35 wells + 3 stream points
    assert w.issues.rowCount() >= 5
    assert w.section_combo.count() == 2
    # change a setting through the UI and run everything
    w.settings_panel.recharge.setValue(20.0)
    w.run_all()
    qtbot.waitUntil(lambda: bool(not w._busy and (w.session.sensitivity is not None or w.last_error)), timeout=180000)
    assert w.last_error is None, w.last_error
    assert w.session.calibration.stats["rmse_ft"] < 12
    assert w.model_view.canvas is not None and w.sens_view.canvas is not None
    w.export_results.__self__  # bound
    from groundflow_viz import export_session
    files = export_session(w.session, str(tmp_path))
    assert any(f.endswith(".pdf") for f in files)
    w.grab().save(str(tmp_path / "screenshot.png"))
