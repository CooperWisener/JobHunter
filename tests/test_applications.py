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


def flags(client, search_id):
    return [j["flag"] and j["flag"]["reason"] for j in client.get(f"/api/searches/{search_id}").json()["jobs"]]


def test_flagged_job_leaves_downloads_and_can_be_put_back(app):
    client, store = app
    ids = add(store, "s1", make_job(), make_job("Nurse", "Mercy"))
    assert flags(client, "s1") == [None, None]
    for reason in ("not_interested", "not_qualified"):      # flagging again changes the reason
        assert client.post(f"/api/searches/s1/jobs/{ids[0]}/flag", json={"reason": reason}).status_code == 204
        assert flags(client, "s1") == [reason, None]
    text = client.post("/api/searches/s1/export", json={"format": "csv"}).content.decode("utf-8-sig")
    assert [r["Job Title"] for r in csv.DictReader(io.StringIO(text))] == ["Nurse"]
    assert client.delete(f"/api/flagged/{ids[0]}").status_code == 204
    assert flags(client, "s1") == [None, None]


def test_flag_covers_later_searches_and_other_sites_but_not_similar_jobs(app):
    client, store = app
    [first] = add(store, "s1", make_job("Data Analyst", "ATC"))
    client.post(f"/api/searches/s1/jobs/{first}/flag", json={"reason": "not_qualified"})
    copy, *_ = add(store, "s2", make_job("Data Analyst", "ATC, Inc.", source="Glassdoor", job_url="https://www.glassdoor.com/job-listing/x?jl=99"),
                   make_job("Senior Data Analyst", "ATC", job_url="https://x.example/2"), make_job("Data Analyst", "Acme", job_url="https://x.example/3"))
    assert flags(client, "s2") == ["not_qualified", None, None]
    client.post(f"/api/searches/s2/jobs/{copy}/flag", json={"reason": "not_interested"})      # still one flag, so one undo is enough
    flag = client.get("/api/searches/s2").json()["jobs"][0]["flag"]
    client.delete(f"/api/flagged/{flag['id']}")
    assert flags(client, "s1") + flags(client, "s2") == [None] * 4


def test_a_job_applied_to_is_never_hidden(app):
    client, store = app
    [job] = add(store, "s1", make_job())
    client.post(f"/api/searches/s1/jobs/{job}/flag", json={"reason": "not_interested"})
    client.post(f"/api/searches/s1/jobs/{job}/applied")
    assert flags(client, "s1") == [None]


def test_bad_flags_are_refused(app):
    client, store = app
    [job] = add(store, "s1", make_job())
    assert client.post(f"/api/searches/s1/jobs/{job}/flag", json={"reason": "other"}).status_code == 422
    assert client.post("/api/searches/s1/jobs/nope/flag", json={"reason": "not_interested"}).status_code == 404


def test_degree_is_read_even_for_searches_saved_before(app):
    client, store = app
    add(store, "s1", make_job(description="Requirements:\n* Master's degree"), make_job("Nurse", "Mercy", description="Kind people wanted"))
    jobs = client.get("/api/searches/s1").json()["jobs"]
    assert [(j["degree"], j["degree_quote"]) for j in jobs] == [("Master's", "Master's degree"), ("", "")]
    rows = list(csv.DictReader(io.StringIO(client.post("/api/searches/s1/export", json={"format": "csv"}).content.decode("utf-8-sig"))))
    assert [r["Degree Needed"] for r in rows] == ["Master's", "Not stated"]


FROM_EXTENSION = {"Origin": "moz-extension://1b2c", "Sec-Fetch-Site": "cross-site", "X-JobHunter-Extension": "1"}


def test_the_extension_can_mark_the_job_being_applied_to(app):
    client, store = app
    add(store, "s1", make_job())
    job = client.get("/api/searches/s1").json()["jobs"][0]
    assert client.get("/api/applying", headers=FROM_EXTENSION).json() == {"name": None}
    assert client.post("/api/applying/applied", headers=FROM_EXTENSION).status_code == 404
    assert client.put("/api/applying", json={"search_id": "s1", "job_id": job["id"]}).status_code == 204
    assert client.get("/api/applying", headers=FROM_EXTENSION).json() == {"name": "Data Analyst at Acme"}
    assert client.post("/api/applying/applied", headers=FROM_EXTENSION).status_code == 204
    assert [a["title"] for a in client.get("/api/applications").json()] == ["Data Analyst"]
    assert client.get("/api/applying").json() == {"name": None}
    client.put("/api/applying", json={"search_id": "s1", "job_id": job["id"]})
    client.put("/api/applying", json=None)
    assert client.get("/api/applying").json() == {"name": None}


def test_the_extension_gets_only_what_it_needs_and_websites_get_nothing(app):
    client, _ = app
    assert client.get("/api/profile", headers=FROM_EXTENSION).status_code == 200
    assert client.post("/api/profile/answers", json=[], headers=FROM_EXTENSION).status_code == 200
    # Chrome and Firefox leave the origin out of some requests.
    assert client.get("/api/profile", headers={k: v for k, v in FROM_EXTENSION.items() if k != "Origin"}).status_code == 200
    for method, path in (("PUT", "/api/profile"), ("DELETE", "/api/profile"), ("GET", "/api/applications"), ("GET", "/api/searches"),
                         ("PUT", "/api/applying"), ("DELETE", "/api/resumes/abc")):
        assert client.request(method, path, headers=FROM_EXTENSION).status_code in (403, 404), (method, path)
    for origin in ("https://example.com", "null", "http://127.0.0.1:9999"):
        assert client.get("/api/profile", headers=FROM_EXTENSION | {"Origin": origin}).status_code == 403
    # Without the header it's treated like any other website. With it, a browser asks first, and is told no.
    assert client.get("/api/profile", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    asked = client.options("/api/profile", headers={"Origin": "https://example.com", "Access-Control-Request-Method": "GET",
                                                    "Access-Control-Request-Headers": "x-jobhunter-extension"})
    assert asked.status_code == 403 and "access-control-allow-origin" not in asked.headers
