import csv
import io
from datetime import date

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from jobhunter.app.searches import job_row
from jobhunter.app.server import create_app
from jobhunter.app.store import KEEP_SEARCHES, Store
from jobhunter.dedupe import make_job_id
from tests.conftest import make_job

SUMMARY = {"status": "done", "count": 1, "found": 1, "hidden": {}, "problems": {}, "searched": ["Data Analyst"]}


def add(store, search_id, *jobs):
    for j in jobs:
        j.job_id = make_job_id(j)
    store.add_search(search_id, {"titles": ["Data Analyst"]}, SUMMARY, [job_row(j) for j in jobs])
    return [j.job_id for j in jobs]


@pytest.fixture
def app(tmp_path):
    return TestClient(create_app(tmp_path / "app.db"), base_url="http://127.0.0.1:8765"), Store(tmp_path / "app.db")


def test_applied_job_is_tracked_and_exported(app):
    client, store = app
    ids = add(store, "s1", make_job(), make_job("Nurse", "Mercy"))
    assert client.get("/api/applications").json() == []
    for _ in range(2):      # marking twice doesn't add it twice
        got = client.post(f"/api/searches/s1/jobs/{ids[0]}/applied").json()
    assert [(a["title"], a["applied_on"], a["notes"]) for a in got] == [("Data Analyst", date.today().isoformat(), "")]
    client.put(f"/api/applications/{ids[0]}", json={"notes": "Spoke to Sam\nCall Monday"})
    jobs = client.get("/api/searches/s1").json()["jobs"]
    assert jobs[0]["application"]["notes"] == "Spoke to Sam\nCall Monday" and jobs[1]["application"] is None

    rows = list(csv.DictReader(io.StringIO(client.post("/api/searches/s1/export", json={"format": "csv"}).content.decode("utf-8-sig"))))
    assert [r["Applied"] for r in rows] == ["Y", "N"]
    ws = load_workbook(io.BytesIO(client.post("/api/searches/s1/export", json={"format": "xlsx"}).content)).active
    col = [c.value for c in ws[1]].index("Applied") + 1
    assert [ws.cell(r, col).value for r in (2, 3)] == ["Y", "N"]

    assert client.delete(f"/api/applications/{ids[0]}").json() == []
    assert client.get("/api/searches/s1").json()["jobs"][0]["application"] is None


def test_applied_survives_new_searches_and_other_sites(app):
    client, store = app
    [first] = add(store, "s1", make_job("Data Analyst", "Acme, Inc."))
    client.post(f"/api/searches/s1/jobs/{first}/applied")
    for i in range(KEEP_SEARCHES + 1):      # the search it came from is cleared out
        add(store, f"n{i}", make_job("Data Analyst", "Acme", source="Glassdoor", job_url="https://www.glassdoor.com/job-listing/x?jl=99"))
    assert client.get("/api/searches/s1").status_code == 404
    job = client.get("/api/searches/n5").json()["jobs"][0]
    assert job["id"] != first and job["application"]["id"] == first
    assert len(client.post(f"/api/searches/n5/jobs/{job['id']}/applied").json()) == 1


def test_jobs_without_a_company_are_not_confused(app):
    client, store = app
    a, b = add(store, "s1", make_job(company="", job_url="https://x.example/1"), make_job(company="", job_url="https://x.example/2"))
    client.post(f"/api/searches/s1/jobs/{a}/applied")
    assert [bool(j["application"]) for j in client.get("/api/searches/s1").json()["jobs"]] == [True, False]


def test_deleting_the_profile_keeps_applications(app):
    client, store = app
    [job] = add(store, "s1", make_job())
    client.post(f"/api/searches/s1/jobs/{job}/applied")
    client.delete("/api/profile")
    assert len(client.get("/api/applications").json()) == 1


def test_unknown_jobs_and_unsafe_notes(app):
    client, store = app
    [job] = add(store, "s1", make_job())
    assert client.post("/api/searches/s1/jobs/nope/applied").status_code == 404
    assert client.put(f"/api/applications/{job}", json={"notes": "x"}).status_code == 404
    client.post(f"/api/searches/s1/jobs/{job}/applied")
    r = client.put(f"/api/applications/{job}", json={"notes": "ssn 123-45-6789"})
    assert r.status_code == 422 and "6789" not in r.text
