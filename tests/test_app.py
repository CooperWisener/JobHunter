import io
import threading
from datetime import date

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from conftest import make_job
from jobhunter.app.export import HEADERS, to_csv, to_xlsx
from jobhunter.app.searches import job_row
from jobhunter.app.server import create_app, find_cities
from jobhunter.search import Progress, SearchRequest, SearchResult, pick_jobs, search_once
from jobhunter.sources import jobspy_src

FORM = {"titles": ["Data Analyst"], "cities": ["Chicago, IL"]}


# ---------- the search itself, with a fake job site ----------

def listing(site, n, **kw):
    return {"site": site, "title": "Data Analyst", "company": f"{site} Co {n}", "location": "Chicago, IL, US",
            "date_posted": date.today(), "job_url": f"https://{site}.com/{n}", "is_remote": False} | kw


@pytest.fixture
def fake_site(monkeypatch):
    """Replaces the real scraper. handlers: site -> function(kwargs) returning rows, or raising."""
    handlers = {}
    calls = []

    def scrape(**kw):
        site = kw["site_name"][0]
        calls.append((site, kw["location"], kw["is_remote"]))
        return pd.DataFrame(handlers[site](kw))

    monkeypatch.setattr(jobspy_src, "scrape_jobs", scrape)
    monkeypatch.setattr(jobspy_src, "RATE_LIMIT_WAIT", 0)
    monkeypatch.setattr(jobspy_src.Settings, "pause_for", lambda self, site: 0)
    handlers["calls"] = calls
    return handlers


def test_search_merges_sites_and_reports_progress(fake_site):
    fake_site["indeed"] = lambda kw: [listing("indeed", 1, description="2+ years of experience"),
                                      listing("indeed", 2, title="Truck Driver")]
    fake_site["glassdoor"] = lambda kw: [listing("glassdoor", 1, company="indeed Co 1")]     # same job
    p = Progress()
    res = search_once(SearchRequest(**FORM), p)
    assert [j.company for j in res.jobs] == ["indeed Co 1"] and res.jobs[0].level == "Entry"
    assert (p.total, p.done, p.found) == (4, 4, 6)      # 2 sites x (city + remote)
    assert res.hidden["title not close enough"] == 2 and res.hidden["duplicate"] == 3
    assert {c[1:] for c in fake_site["calls"]} == {("Chicago, IL", False), ("United States", True)}


def test_one_site_failing_keeps_the_other(fake_site):
    def blocked(kw):
        raise RuntimeError("status code 429 (blocked)")
    fake_site["indeed"], fake_site["glassdoor"] = blocked, lambda kw: [listing("glassdoor", 1)]
    p = Progress()
    res = search_once(SearchRequest(**FORM), p)
    assert len(res.jobs) == 1 and p.problems == {"indeed": "blocked us for now"} and p.done == p.total


def test_waiting_to_retry_is_reported(fake_site):
    p, seen = Progress(), []

    def refuses_once(kw):
        seen.append(list(p.waiting))
        if len(seen) == 1:
            raise RuntimeError("status code 403 (blocked)")
        return [listing("glassdoor", 1)]
    fake_site["glassdoor"] = refuses_once
    res = search_once(SearchRequest(**FORM | {"sites": ["glassdoor"], "remote": "no"}), p)
    assert seen == [[], ["glassdoor"]] and p.waiting == [] and p.problems == {} and len(res.jobs) == 1


def test_cancel_stops_early_and_keeps_what_was_found(fake_site):
    cancel = threading.Event()

    def then_cancel(kw):
        cancel.set()
        return [listing("indeed", 1)]
    fake_site["indeed"] = then_cancel
    res = search_once(SearchRequest(**FORM | {"sites": ["indeed"], "cities": ["Chicago, IL", "Denver, CO"]}), cancel=cancel)
    assert len(fake_site["calls"]) == 1 and len(res.jobs) == 1


def test_filters_from_the_form():
    def run(jobs, **form):
        req = SearchRequest(**FORM | form)
        return [j.company for j in pick_jobs(jobs, req, req.settings()).jobs]

    def jobs():
        return [make_job(company="entry", description="1+ years of experience"),
                make_job(company="mid", description="4+ years of experience", min_amount=90000, interval="yearly"),
                make_job("Senior Data Analyst", company="senior", min_amount=60, interval="hourly"),
                make_job(company="unclear", min_amount=20, max_amount=25, interval="hourly")]
    assert set(run(jobs())) == {"entry", "mid", "senior", "unclear"}
    assert set(run(jobs(), levels=["entry"])) == {"entry", "unclear"}
    assert run(jobs(), levels=["entry"], include_unclear=False) == ["entry"]
    assert set(run(jobs(), min_salary=80000)) == {"entry", "mid", "senior"}      # no listed pay is kept
    assert "senior" not in run(jobs(), exclude_words=["Senior"])


# ---------- downloads ----------

def rows():
    evil = make_job('=HYPERLINK("http://bad","x")', company="@cmd", job_id="a", level="Entry", match_score=91.0,
                    min_amount=30, interval="hourly", date_collected=date(2026, 12, 26), description="x\x07y")
    return [job_row(evil), job_row(make_job("Analyst \x07 Zoë", job_id="b", date_posted=None, apply_url="javascript:x"))]


def test_excel_reopens_with_links_dates_and_no_formulas():
    ws = load_workbook(io.BytesIO(to_xlsx(rows()))).active
    first = {h: ws.cell(2, i) for i, h in enumerate(HEADERS, 1)}
    assert first["Job Title"].data_type == "s" and first["Job Title"].value.startswith("=HYPERLINK")
    assert first["Date Collected"].value.date() == date(2026, 12, 26)
    assert first["Apply Link"].hyperlink.target.startswith("https://") and first["Salary Range"].value == "$62,400"
    assert ws.freeze_panes == "A2" and ws.data_validations.dataValidation[0].formula1 == '"Y,N,Maybe"'
    assert ws.cell(3, 2).value == "Analyst  Zoë"
    assert ws.cell(3, HEADERS.index("Apply Link") + 1).value is None
    load_workbook(io.BytesIO(to_xlsx([])))


def test_csv_neutralizes_formulas():
    text = to_csv(rows()).decode("utf-8-sig")
    assert "\"'=HYPERLINK" in text and ",'@cmd," in text and "Zoë" in text


# ---------- the server ----------

@pytest.fixture
def client(tmp_path):
    gate = threading.Event()

    def search(req, progress, cancel):
        progress.total, progress.done = 4, 1
        while not gate.wait(0.01) and not cancel.is_set():
            pass
        if req.titles == ["Crash Test"]:
            raise RuntimeError("boom")
        return SearchResult([make_job(job_id="a"), make_job("Data Analyst II", job_id="b")], 9, {"duplicate": 7})

    app = create_app(tmp_path / "app.db", search)
    c = TestClient(app, base_url="http://127.0.0.1:8765")
    c.gate, c.wait = gate, lambda: app.state.searches._current.thread.join(5)
    return c


def test_search_lifecycle_and_export(client):
    sid = client.post("/api/searches", json=FORM).json()["id"]
    s = client.get(f"/api/searches/{sid}").json()
    assert s["status"] == "running" and s["progress"]["total"] == 4
    assert client.post("/api/searches", json=FORM).status_code == 409
    assert client.get("/api/searches").json()["running"] == sid
    client.gate.set()
    client.wait()
    s = client.get(f"/api/searches/{sid}").json()
    assert (s["status"], s["count"], len(s["jobs"])) == ("done", 2, 2)
    r = client.post(f"/api/searches/{sid}/export", json={"format": "csv", "ids": ["b"]})
    assert r.text.count("\r\n") == 2 and "Data Analyst II" in r.text
    assert "data-analyst-" in r.headers["content-disposition"]
    r = client.post(f"/api/searches/{sid}/export", json={"format": "xlsx"})
    assert load_workbook(io.BytesIO(r.content)).active.max_row == 3
    assert client.get("/api/searches").json()["recent"][0]["id"] == sid


def test_cancel_and_failure(client):
    sid = client.post("/api/searches", json=FORM).json()["id"]
    assert client.post(f"/api/searches/{sid}/cancel").json() == {"cancelled": True}
    client.wait()
    assert client.get(f"/api/searches/{sid}").json()["status"] == "cancelled"
    client.gate.set()
    sid = client.post("/api/searches", json=FORM | {"titles": ["Crash Test"]}).json()["id"]
    client.wait()
    assert client.get(f"/api/searches/{sid}").json()["status"] == "failed"
    assert client.get("/api/searches/nope").status_code == 404


def test_saved_searches(client):
    client.post("/api/saved", json=FORM)
    saved = client.post("/api/saved", json=FORM | {"titles": ["data analyst"], "radius": 50}).json()
    assert [(s["title"], s["request"]["radius"]) for s in saved] == [("data analyst", 50)]
    assert client.delete(f"/api/saved/{saved[0]['id']}").json() == []


@pytest.mark.parametrize("bad,text", [
    ({"titles": []}, "at least one job title"), ({"titles": ["!!!"]}, "job title"),
    ({"titles": list("abcdef")}, "job title"), ({"titles": [f"Job {c}{c}" for c in "abcdef"]}, "up to 5 job titles"), ({"cities": ["Chicago"]}, "City, ST"),
    ({"cities": ["Paris, FR"]}, "City, ST"), ({"cities": []}, "at least one city"),
    ({"cities": [f"{c}1, IL" for c in "ABCDEF"]}, "up to 5 cities"), ({"levels": []}, "levels"),
    ({"sites": ["monster"]}, "sites"), ({"posted_within_days": 400}, "posted within days"),
])
def test_bad_input_gets_a_readable_error(client, bad, text):
    r = client.post("/api/searches", json=FORM | bad)
    assert r.status_code == 422 and text in r.json()["error"]


def test_other_websites_are_refused(client):
    for origin in ("https://evil.com", "null", "http://localhost.evil.com"):
        assert client.post("/api/searches", json=FORM, headers={"Origin": origin}).status_code == 403
    assert client.get("/api/saved", headers={"Host": "evil.com"}).status_code == 400
    # another program's page on this computer is refused too
    assert client.get("/api/saved", headers={"Origin": "http://localhost:5173"}).status_code == 403
    assert client.get("/api/saved", headers={"Origin": "http://127.0.0.1:8765"}).status_code == 200
    for site, code in (("cross-site", 403), ("same-site", 403), ("same-origin", 200), ("none", 200)):
        r = client.get("/api/profile", headers={"Sec-Fetch-Site": site})
        assert r.status_code == code and r.headers["cache-control"] == "no-store"
    r = client.get("/api/profile")
    assert r.headers["x-frame-options"] == "DENY" and "frame-ancestors 'none'" in r.headers["content-security-policy"]


def test_city_lookup():
    assert find_cities("chic")[0] == "Chicago, IL"
    assert find_cities("saint paul")[0] == "St. Paul, MN"
    assert find_cities("Portland,or") == ["Portland, OR"]
    assert find_cities("x") == [] and find_cities("zzzz") == []


# ---------- several titles in one search ----------

def test_every_title_is_searched_in_every_city(fake_site):
    fake_site["indeed"] = lambda kw: [listing("indeed", 1), listing("indeed", 2, title="Registered Nurse"),
                                      listing("indeed", 3, title="Truck Driver")]
    p = Progress()
    req = SearchRequest(titles=["Data Anaylst", "Registered Nurse", "data analyst"], sites=["indeed"],
                        cities=["Chicago, IL", "Madison, WI"])
    res = search_once(req, p)
    assert p.searched == ["Data Analyst", "Registered Nurse"]       # spelling fixed, repeat dropped
    assert (p.total, p.done, len(fake_site["calls"])) == (6, 6, 6)  # 2 titles x (2 cities + remote)
    assert {(j.title, j.category) for j in res.jobs} == {("Data Analyst", "Data Analyst"),
                                                         ("Registered Nurse", "Registered Nurse")}


def test_level_uses_the_title_each_job_matched():
    """"Manager" isn't seniority for a Project Manager search, but still is for a Data Analyst one."""
    req = SearchRequest(titles=["Project Manager", "Data Analyst"], cities=["Chicago, IL"])
    jobs = pick_jobs([make_job("Project Manager", company="a"), make_job("Data Analyst Manager", company="b")],
                     req, req.settings()).jobs
    levels = {j.company: (j.category, j.level) for j in jobs}
    assert levels["a"] == ("Project Manager", "Unclear")
    assert levels["b"] == ("Data Analyst", "Senior")


def test_download_names_the_searched_title():
    from jobhunter.app.export import filename
    assert filename(["Data Analyst"], "2026-12-26T10:00", "csv") == "data-analyst-2026-12-26.csv"
    assert filename(["Data Analyst", "Nurse", "Cook"], "2026-12-26T10:00", "csv") == "data-analyst-and-2-more-2026-12-26.csv"
    text = to_csv([job_row(make_job(job_id="a", category="Data Analyst"))]).decode("utf-8-sig")
    assert "Searched For" in text.splitlines()[0]
