"""Matching imported applications to listings."""
import pytest
from fastapi.testclient import TestClient

from jobhunter.app.applied import link_key, same_company, same_job, same_place, same_title
from jobhunter.app.searches import job_row
from jobhunter.app.server import create_app
from jobhunter.app.store import Store
from jobhunter.dedupe import make_job_id
from tests.conftest import make_job

SUMMARY = {"status": "done", "count": 1, "found": 1, "hidden": {}, "problems": {}, "searched": ["Data Analyst"]}


def job(title="Data Analyst", company="Acme", location="Chicago, IL", link="", applied_on="2026-12-03"):
    return {"title": title, "company": company, "location": location, "link": link, "applied_on": applied_on, "notes": "", "source": ""}


@pytest.mark.parametrize("a,b,same", [
    ("Chicago, IL", "Chicago, Illinois 60601", True), ("Chicago", "Chicago, IL", True), ("Chicago IL", "Chicago, IL, US", True),
    ("NYC", "New York, NY", True), ("New York", "New York, New York", True), ("Greater Chicago Area", "Chicago, IL", True), ("Chicago, IL (Hybrid)", "Chicago, IL", True),
    ("Remote", "Remote, US", True), ("Boston, MA or Chicago, IL", "Chicago, IL", True), ("Washington, DC", "Washington, District of Columbia", True),
    ("Remote", "Chicago, IL", None), ("", "Chicago, IL", None), ("IL", "Chicago, IL", None), ("United States", "Chicago, IL", None),
    ("Chicago, IL", "Denver, CO", False), ("Portland, OR", "Portland, ME", False), ("New Orleans, LA", "Los Angeles, CA", False), ("LA", "Los Angeles, CA", True), ("Washington", "Washington, DC", True),
    ("Seattle, WA", "Washington, DC", False), ("New York", "Buffalo, NY", None), ("Austin, TX / Remote", "Austin, Texas", True), ("CO", "Chicago, IL", False),
])
def test_places(a, b, same):
    assert same_place(a, b) is same and same_place(b, a) is same


@pytest.mark.parametrize("a,b,same", [
    ("Acme, Inc.", "ACME", True), ("JP Morgan", "JPMorgan", True), ("Amazon", "Amazon Web Services", None), ("Accenture", "Accentrue", None),
    ("Acme", "Ace", False), ("Apple", "Apple Leisure Group", None), ("", "", False), ("Delta", "Delphi", False),
])
def test_companies(a, b, same):
    assert same_company(a, b) is same and same_company(b, a) is same


@pytest.mark.parametrize("a,b,same", [
    ("Sr. Data Analyst", "Senior Data Analyst", True), ("Data Analyst (Remote)", "Data Analyst", True), ("Data Analyst II", "Data Analyst", None),
    ("Data Analyst", "Data Analyst, Marketing", None), ("Data Anaylst", "Data Analyst", None), ("Senior Data Analyst", "Data Analyst", False),
    ("Data Analyst Intern", "Data Analyst", False), ("Data Analyst", "Data Engineer", False), ("Analyst", "Data Analyst", False),
    ("Marketing Manager", "Marketing Coordinator", False),
])
def test_titles(a, b, same):
    assert same_title(a, b) is same and same_title(b, a) is same


@pytest.mark.parametrize("a,b", [
    ("https://www.linkedin.com/jobs/view/data-analyst-at-acme-4012345678/?refId=x", "https://linkedin.com/jobs/collections/recommended/?currentJobId=4012345678"),
    ("https://www.indeed.com/viewjob?jk=abc123def4567890&from=x", "https://indeed.com/rc/clk?jk=abc123def4567890"),
    ("https://boards.greenhouse.io/acme/jobs/4567890", "https://acme.com/careers?gh_jid=4567890"),
    ("https://jobs.lever.co/acme/1b2c3d4e-0000-4000-8000-000000000000/apply", "https://jobs.lever.co/acme/1b2c3d4e-0000-4000-8000-000000000000?lever-source=Indeed"),
])
def test_links_to_one_listing_agree(a, b):
    assert link_key(a) == link_key(b) != ""


@pytest.mark.parametrize("link", ["", "https://www.linkedin.com/jobs/", "https://acme.com/careers", "https://www.indeed.com", "https://jobs.lever.co/acme"])
def test_a_careers_page_is_not_one_job(link):
    assert link_key(link) == ""


def test_same_link_wins_and_a_missing_title_is_unsure():
    link = "https://www.indeed.com/viewjob?jk=abc123def4567890"
    assert same_job(job("Analyst 3", "Acme Holdings", "", link), job(link=link)) is True
    assert same_job(job(title=""), job()) is None
    assert same_job(job(company=""), job()) is False


@pytest.fixture
def app(tmp_path):
    client = TestClient(create_app(tmp_path / "app.db"), base_url="http://127.0.0.1:8765")
    store = Store(tmp_path / "app.db")

    def search(name, *jobs):
        for j in jobs:
            j.job_id = make_job_id(j)
        store.add_search(name, {"titles": ["Data Analyst"]}, SUMMARY, [job_row(j) for j in jobs])
    return client, search


def marks(client, name="s1"):
    return ["applied" if j["application"] else "maybe" if j["maybe"] else "" for j in client.get(f"/api/searches/{name}").json()["jobs"]]


def test_import_marks_listings_already_found_and_found_later(app):
    client, search = app
    search("s1", make_job(), make_job(title="Data Analyst II", location="Chicago, IL"), make_job(company="Diner"), make_job(location="Denver, CO"))
    got = client.post("/api/applications/import", json=[job()]).json()
    assert (got["added"], got["already"], got["matched"], got["maybe"]) == (1, 0, 1, 1)
    assert marks(client) == ["applied", "maybe", "", ""]
    search("s2", make_job(source="glassdoor", job_url="https://www.glassdoor.com/job-listing/j?jl=1009999999"), make_job(company="Acme Labs"))
    assert marks(client, "s2") == ["applied", "maybe"]
    maybe = client.get("/api/searches/s2").json()["jobs"][1]["maybe"]
    assert maybe["company"] == "Acme" and maybe["applied_on"] == "2026-12-03"
    csv = client.post("/api/searches/s1/export", json={"format": "csv"}).content.decode("utf-8-sig").splitlines()
    assert [line.rsplit(",", 1)[1] for line in csv[1:]] == ["Y", "Maybe", "N", "N"]


def test_importing_again_adds_nothing_and_undo_takes_back_only_that_import(app):
    client, search = app
    search("s1", make_job())
    first = client.get("/api/searches/s1").json()["jobs"][0]
    client.post(f"/api/searches/s1/jobs/{first['id']}/applied")
    jobs = [job(applied_on=""), job("Nurse", "Mercy", ""), job("Nurse", "Mercy", ""), job("Cook", "Diner", applied_on="2025-01-05"), job("Cook", "Diner")]
    got = client.post("/api/applications/import", json=jobs).json()
    assert (got["added"], got["already"]) == (3, 2)
    assert client.post("/api/applications/import", json=jobs).json()["added"] == 0
    assert len(client.get("/api/applications").json()) == 4
    left = client.delete(f"/api/applications/imports/{got['batch']}").json()
    assert [a["company"] for a in left] == ["Acme"]


def test_answering_whether_it_was_the_same_job(app):
    client, search = app
    search("s1", make_job(title="Data Analyst II"), make_job(title="Data Analyst, Sales"))
    client.post("/api/applications/import", json=[job()])
    yes, no = client.get("/api/searches/s1").json()["jobs"]
    application = yes["maybe"]["application_id"] if "application_id" in yes["maybe"] else yes["maybe"]["id"]
    for j, same in ((yes, True), (no, False)):
        assert client.post(f"/api/searches/s1/jobs/{j['id']}/same", json={"application_id": application, "same": same}).status_code == 204
    assert marks(client) == ["applied", ""]
    search("s2", make_job(title="Data Analyst II", job_url="https://x.com/1"), make_job(title="Data Analyst, Sales", job_url="https://x.com/2"))
    assert marks(client, "s2") == ["applied", ""], "the answers should count for other sites' copies"
    assert client.post(f"/api/searches/s1/jobs/{no['id']}/same", json={"application_id": "gone", "same": True}).status_code == 404
    client.delete(f"/api/applications/{application}")
    assert marks(client) == ["", ""]


def test_saying_a_sure_match_was_another_job_keeps_the_imported_record(app):
    client, search = app
    search("s1", make_job())
    client.post("/api/applications/import", json=[job() | {"notes": "Call back"}])
    listing = client.get("/api/searches/s1").json()["jobs"][0]
    assert listing["application"]["imported"]
    say = lambda same: client.post(f"/api/searches/s1/jobs/{listing['id']}/same", json={"application_id": listing["application"]["id"], "same": same})   # noqa: E731
    say(False)
    assert marks(client) == [""] and client.get("/api/applications").json()[0]["notes"] == "Call back"
    client.post(f"/api/searches/s1/jobs/{listing['id']}/applied")
    assert marks(client) == ["applied"] and len(client.get("/api/applications").json()) == 2


def test_reading_a_file_saves_nothing_and_bad_ones_are_explained(app):
    client, _ = app
    got = client.post("/api/applications/read", content=b"Company,Role\nAcme,Data Analyst\n").json()
    assert got["jobs"][0]["title"] == "Data Analyst" and client.get("/api/applications").json() == []
    assert client.post("/api/applications/read", content=b"%PDF-1.7").json() == {"error": "That isn't a CSV or Excel file."}
    assert client.post("/api/applications/read", params={"columns": "[1]"}, content=b"a,b\n1,2").status_code == 422
    assert client.post("/api/applications/read", content=b"x" * (10 * 1024 * 1024 + 1)).status_code == 422
    assert client.post("/api/applications/read", content=b"a", headers={"Origin": "https://example.com"}).status_code == 403


@pytest.mark.parametrize("bad", [{"link": "javascript:alert(1)"}, {"title": "", "company": ""}, {"applied_on": "2026-13-01"}, {"notes": "123-45-6789"}])
def test_bad_imports_are_refused_whole(app, bad):
    client, _ = app
    assert client.post("/api/applications/import", json=[job(), job() | bad]).status_code == 422
    assert client.get("/api/applications").json() == []


def test_lists_saved_before_imports_existed_still_open(tmp_path):
    import sqlite3
    db = sqlite3.connect(tmp_path / "app.db")
    db.execute("CREATE TABLE applications (id TEXT PRIMARY KEY, opening TEXT, title TEXT, company TEXT, location TEXT, link TEXT, source TEXT, applied_on TEXT, notes TEXT)")
    db.execute("INSERT INTO applications VALUES ('1', NULL, 'Cook', 'Diner', '', '', '', '2026-12-01', 'hi')")
    db.commit()
    db.close()
    store = Store(tmp_path / "app.db")
    assert store.import_applications([job()])["added"] == 1
    assert [a["notes"] for a in store.applications()] == ["", "hi"]
