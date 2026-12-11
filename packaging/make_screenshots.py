"""Regenerate docs/screenshots/*.png from the sample project.

    python packaging/make_screenshots.py
"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "screenshots")


def main():
    from PySide6.QtWidgets import QApplication
    from groundflow_app.main_window import MainWindow

    app = QApplication.instance() or QApplication(sys.argv)
    w = MainWindow(interactive=False)
    w.resize(1600, 1000)
    w.show()

    def wait(cond, timeout=300):
        t0 = time.time()
        while not cond():
            app.processEvents()
            time.sleep(0.05)
            if time.time() - t0 > timeout:
                raise TimeoutError
        for _ in range(20):
            app.processEvents()

    w.open_project(os.path.join(ROOT, "examples", "sample.gfp.json"))
    wait(lambda: not w._busy and (w.session.project is not None or w.last_error))
    w.run_all()
    wait(lambda: not w._busy and (w.session.sensitivity is not None or w.last_error))
    if w.last_error:
        raise SystemExit(w.last_error)

    os.makedirs(OUT, exist_ok=True)
    for idx, name in ((1, "cross_sections_tab"), (2, "water_table_tab"), (3, "flow_model_tab"), (4, "sensitivity_tab")):
        w.tabs.setCurrentIndex(idx)
        wait(lambda: True)
        w.grab().save(os.path.join(OUT, name + ".png"))
        print("wrote", name)
    w.close()


if __name__ == "__main__":
    main()
