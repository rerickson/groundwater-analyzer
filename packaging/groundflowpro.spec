# PyInstaller spec — builds a one-folder app (fast start, AV-friendlier than one-file).
#   pyinstaller packaging/groundflowpro.spec --noconfirm
# Output: dist/GroundFlowPro/GroundFlowPro(.exe)
import os
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
datas = collect_data_files("flopy") + collect_data_files("pykrige")
datas += [(os.path.join(ROOT, "examples", "Sample_Wells.xlsx"), "examples"),
          (os.path.join(ROOT, "examples", "sample.gfp.json"), "examples")]
datas += [(os.path.join(ROOT, f), ".") for f in ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md")]
hidden = collect_submodules("groundflow") + collect_submodules("groundflow_viz") + collect_submodules("groundflow_app")
hidden += ["scipy.special._cdflib", "pykrige.uk", "pykrige.ok"]

# Qt modules the app does not use (keeps the installer small)
qt_excludes = [f"PySide6.{m}" for m in (
    "QtWebEngineCore", "QtWebEngineWidgets", "QtWebEngineQuick", "QtQuick", "QtQuick3D", "QtQml", "Qt3DCore",
    "Qt3DRender", "QtMultimedia", "QtMultimediaWidgets", "QtCharts", "QtDataVisualization", "QtGraphs",
    "QtBluetooth", "QtNfc", "QtPositioning", "QtLocation", "QtSensors", "QtSerialPort", "QtSql", "QtTest",
    "QtPdf", "QtPdfWidgets", "QtDesigner", "QtSpatialAudio", "QtTextToSpeech", "QtRemoteObjects")]

a = Analysis(
    [os.path.join(SPECPATH, "launcher.py")],
    pathex=[os.path.join(ROOT, "src")],
    datas=datas,
    hiddenimports=hidden,
    excludes=qt_excludes + ["tkinter", "IPython", "jupyter", "notebook", "pytest", "PyQt5", "PyQt6"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="GroundFlowPro", console=False,
          icon=os.path.join(SPECPATH, "groundflow.ico") if os.path.exists(os.path.join(SPECPATH, "groundflow.ico")) else None,
          version=os.path.join(SPECPATH, "version_info.txt") if os.path.exists(os.path.join(SPECPATH, "version_info.txt")) else None)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="GroundFlowPro")
