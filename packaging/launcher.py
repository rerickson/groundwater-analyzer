"""PyInstaller entry point. Double-click starts the desktop app;
`GroundFlowPro.exe run workbook.xlsx -c project.gfp.json -o out` runs headless."""
import multiprocessing
import sys

if __name__ == "__main__":
    multiprocessing.freeze_support()
    from groundflow_app.cli import main
    sys.exit(main())
