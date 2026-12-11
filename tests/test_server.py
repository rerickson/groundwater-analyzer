"""Web API tests (FastAPI TestClient; no network)."""
import io
import zipfile

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from groundflow_server.app import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


@pytest.fixture(scope="module")
def project(client):
    r = client.post("/api/examples/sample/open")
    assert r.status_code == 200, r.text
    return r.json()


def test_health_and_examples(client):
    assert client.get("/api/health").json()["status"] == "ok"
    ex = client.get("/api/examples").json()
    assert ex[0]["key"] == "sample" and ex[0]["available"]


def test_open_example_preloads_sample(project):
    assert project["summary"]["wells"] == 35
    assert set(project["section_lines"]) == {"WE", "NS"}
    assert any("W05 Club" in i["where"] for i in project["issues"])
    assert project["config"]["model"]["rivers"][0]["name"] == "Main River"


def test_sections(client, project):
    d = client.get(f"/api/projects/{project['id']}/sections").json()
    assert d["ve"] == 10
    names = {s["name"]: s for s in d["sections"]}
    we = names["WE"]
    assert we["ends"][0].endswith("(West)")
    assert len(we["xs"]) == len(we["ground"]) == len(we["td"]) <= 460
    assert we["wells"][0]["id"] == "Muni"


def test_full_workflow_matches_desktop(client, project):
    pid = project["id"]
    wt = client.post(f"/api/projects/{pid}/water-table").json()
    assert wt["summary"]["n_used"] == 31
    assert len(wt["z"]) == len(wt["gy_km"]) and len(wt["z"][0]) == len(wt["gx_km"])
    m = client.post(f"/api/projects/{pid}/model").json()
    assert m["stats"]["rmse_ft"] == pytest.approx(10.9, abs=0.2)
    river = [b for b in m["budget"] if b["item"] == "Main River"][0]
    assert river["cfs"] == pytest.approx(137, rel=0.05)
    s = client.post(f"/api/projects/{pid}/sensitivity").json()
    assert s["most_sensitive"] == "Recharge"
    assert s["rows"][0]["parameter"] == "Saturated thickness"


def test_config_patch_invalidates_downstream(client, project):
    pid = project["id"]
    client.post(f"/api/projects/{pid}/model")
    r = client.patch(f"/api/projects/{pid}/config", json={"model": {"recharge_in_yr": 15}}).json()
    assert r["config"]["model"]["recharge_in_yr"] == 15
    assert r["status"]["water_table"] is True and r["status"]["model"] is False
    assert client.get(f"/api/projects/{pid}/model").status_code == 409
    bad = client.patch(f"/api/projects/{pid}/config", json={"section_ve": 25})
    assert bad.status_code == 422
    client.patch(f"/api/projects/{pid}/config", json={"model": {"recharge_in_yr": 20}})


def test_export_zip(client, project):
    pid = project["id"]
    client.post(f"/api/projects/{pid}/sensitivity")
    r = client.get(f"/api/projects/{pid}/export.zip")
    assert r.status_code == 200
    names = zipfile.ZipFile(io.BytesIO(r.content)).namelist()
    assert "Sample_Wells_report.pdf" in names and "results.json" in names


def test_unknown_project_404(client):
    assert client.get("/api/projects/nope").status_code == 404
