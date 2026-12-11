import os
import sys
import pytest

HERE = os.path.dirname(__file__)
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
EXAMPLES = os.path.join(ROOT, "examples")
WORKBOOK = os.path.join(EXAMPLES, "Sample_Wells.xlsx")
CONFIG = os.path.join(EXAMPLES, "sample.gfp.json")


@pytest.fixture(scope="session")
def session():
    from groundflow.config import ProjectConfig
    from groundflow.pipeline import Session
    s = Session(ProjectConfig.load(CONFIG))
    s.load(WORKBOOK)
    s.build_sections()
    s.run_water_table()
    s.run_model()
    return s
