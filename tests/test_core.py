"""Core library tests: loading/validation, sections, water table, solver
verification against analytical solutions, and regression against the
sample-dataset results produced during prototyping."""
import json
import numpy as np
import pytest
from dataclasses import replace

from conftest import WORKBOOK, CONFIG
from groundflow import load_project, validate_project
from groundflow.io_excel import parse_screen
from groundflow.lithology import normalize
from groundflow.config import ProjectConfig, ModelConfig


# ---------------------------------------------------------------- input
def test_parse_screen_variants():
    assert parse_screen("Screened 78-99")[0] == (78, 99)
    scr, rev, _ = parse_screen("Screened 85-80")
    assert scr == (80, 85) and rev
    assert parse_screen("OE")[2] is True
    assert parse_screen("Perf 20 - 35 ft")[0] == (20, 35)


@pytest.mark.parametrize("desc,code", [("Cem. Outwash", "CEM"), ("Outwash", "OUT"), ("Silt and Clay", "FINE"),
                                       ("Crs Gravel", "CRS"), ("Fill", "FILL"), ("SWL", "SWL"), ("Water", "WATER"),
                                       ("Shale", "BEDROCK"), ("Gravel and Sand", "OUT")])
def test_lithology_normalize(desc, code):
    assert normalize(desc) == code


def test_load_sample():
    p = load_project(WORKBOOK)
    s = p.summary()
    assert s["wells"] == 35 and s["stream_points"] == 3
    assert set(p.sections) == {"WE", "NS"}
    assert p.wells["Muni"].head == pytest.approx(51.3)
    assert p.wells["W10"].head is None                     # '?' water level
    assert p.wells["W05 Club"].screen == (80, 85)


def test_validation_flags_known_problems():
    msgs = " | ".join(f"{i.where}: {i.message}" for i in validate_project(load_project(WORKBOOK)))
    for expected in ("W05 Club", "W06 T1 / W06 T2", "1969-2008", "W15", "re-ordered"):
        assert expected in msgs


def test_config_roundtrip(tmp_path):
    c = ProjectConfig.load(CONFIG)
    f = tmp_path / "p.gfp.json"
    c.save(f)
    assert ProjectConfig.load(f).to_dict() == c.to_dict()


# ---------------------------------------------------------------- sections
def test_sections_ordered_and_labelled(session):
    we = session.sections["WE"]
    d = [w.d_ft for w in we.wells]
    assert d == sorted(d)
    assert we.ends[0].endswith("(West)") and we.ends[1].endswith("(East)")
    assert [w.id for w in we.wells][:2] == ["Muni", "MainR"]
    assert 60000 < we.length_ft < 66000
    # water table never above ground at the wells
    for w in we.wells:
        if w.swl_elev is not None:
            assert w.swl_elev <= w.ground


# ---------------------------------------------------------------- water table
def test_water_table_regression(session):
    wt = session.water_table
    assert sum(p.used for p in wt.points) == 31
    assert 280 < wt.flow_azimuth_deg < 295
    assert wt.gradient_ft_per_ft * 1000 == pytest.approx(2.36, abs=0.1)
    assert wt.loo_rmse == pytest.approx(14.3, abs=0.5)
    assert {p.id for p in wt.points if p.flagged} == {"W19", "Town 3"}


# ---------------------------------------------------------------- solver verification
def _uniform_model(session, **kw):
    from groundflow.flowmodel import FlowModel
    cfg = ModelConfig(cell_m=250, bounds=[481000, 504000, 5181500, 5192000], chd_edges=["W", "E"],
                      rivers=[], k_split=None, calibrate=False, **kw)
    m = FlowModel(session.project, session.water_table, cfg)
    m.h_krig[:] = 100.0
    return m


def test_recharge_mound_matches_analytical(session):
    """1D recharge between equal fixed heads: h = h0 + R/(2T) x (L - x)."""
    m = _uniform_model(session)
    p = replace(m.default_params(), k_zones=[500.0], thickness=100.0)
    sol = m.solve(p)
    L = (m.nc - 1) * m.dft
    x = np.arange(m.nc) * m.dft
    ana = 100 + p.recharge / (2 * 500 * 100) * x * (L - x)
    assert np.abs(sol.head[m.nr // 2] - ana).max() < 1e-6


def test_linear_flow_between_heads(session):
    """No recharge, heads 150 (W) and 50 (E): exactly linear profile."""
    m = _uniform_model(session)
    m.h_krig[:, 0] = 150; m.h_krig[:, -1] = 50
    sol = m.solve(replace(m.default_params(), k_zones=[300.0], recharge=0.0))
    assert np.allclose(sol.head[5], np.linspace(150, 50, m.nc), atol=1e-6)


def test_mass_balance_closes(session):
    b = session.calibration.solution.budget
    total_in = b["recharge"] + sum(v for v in b["edges"].values() if v > 0)
    assert abs(b["closure"]) < 1e-6 * total_in


# ---------------------------------------------------------------- regression (prototype results)
def test_calibration_regression(session):
    c = session.calibration
    k1, k2, cond = np.exp(c.solution.params.vector())
    assert k1 == pytest.approx(603, rel=0.03)
    assert k2 == pytest.approx(642, rel=0.03)
    assert c.stats["rmse_ft"] == pytest.approx(10.9, abs=0.2)
    gain = -c.solution.budget["rivers"]["Main River"] / 86400
    assert gain == pytest.approx(137, rel=0.05)


def test_sensitivity_ranking(session):
    sr = session.run_sensitivity()
    from groundflow.sensitivity import SensitivityResult
    s = session.sensitivity
    assert s.most_sensitive() == "Recharge"
    top = s.ranked()[0]["parameter"]
    assert top == "Saturated thickness"
    assert any("cannot separate K from recharge" in n for n in s.notes)
    assert s.css["River-bed depth"] == pytest.approx(0, abs=1e-6)


def test_results_json_serializable(session, tmp_path):
    f = tmp_path / "r.json"
    session.save_results(f)
    d = json.loads(f.read_text())
    assert d["model"]["stats"]["n_obs"] == 31
    assert "sections" in d and "water_table" in d


def test_mf6_export(session, tmp_path):
    pytest.importorskip("flopy")
    from groundflow.export_mf6 import export_mf6
    files = export_mf6(session.model, session.calibration.solution.params, str(tmp_path / "mf6"))
    for f in ("mfsim.nam", "groundflow.dis", "groundflow.npf", "groundflow.riv", "groundflow.chd"):
        assert f in files


def test_core_has_no_ui_or_plotting_dependencies():
    """Architecture guard: the core library must stay usable from a web server."""
    import subprocess, sys, os
    code = ("import sys; sys.path.insert(0, 'src'); import groundflow, groundflow.pipeline, groundflow.export_mf6; "
            "bad = [m for m in sys.modules if m.split('.')[0] in ('matplotlib', 'PySide6', 'groundflow_viz', 'groundflow_app')]; "
            "print(bad); sys.exit(1 if bad else 0)")
    r = subprocess.run([sys.executable, "-c", code], cwd=os.path.join(os.path.dirname(__file__), ".."),
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_point_in_polygon():
    from groundflow.watertable import points_in_polygon
    sq = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], float)
    assert points_in_polygon(np.array([[0.5, 0.5], [1.5, 0.5], [-0.1, 0.2]]), sq).tolist() == [True, False, False]


def test_kriging_survives_coincident_wells(session, monkeypatch):
    """Regression for the Windows build failure: W06 T1/T2 share a location, which made the
    ground-surface kriging matrix exactly singular. Emulate a strict LAPACK that rejects
    near-singular (ill-conditioned) matrices, and check the model still builds."""
    import scipy.linalg
    from groundflow.flowmodel import FlowModel
    real_inv = scipy.linalg.inv

    def strict_inv(a, *args, **kw):
        a = np.asarray(a)
        if np.linalg.cond(a) > 1e12:
            raise np.linalg.LinAlgError("A singular matrix detected (emulated strict LAPACK)")
        return real_inv(a, *args, **kw)

    monkeypatch.setattr(scipy.linalg, "inv", strict_inv)
    m = FlowModel(session.project, session.water_table, session.config.model)
    assert np.isfinite(m.ground).all()


def test_merge_coincident():
    from groundflow.watertable import merge_coincident
    x, y, v = merge_coincident([0, 1, 100], [0, 1, 100], [10, 20, 30], tol=5)
    assert len(x) == 2 and sorted(v.tolist()) == [15, 30]
