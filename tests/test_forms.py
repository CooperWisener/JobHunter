import pytest
import requests

from jobhunter.app import forms
from jobhunter.app.forms import CLOSED, ELSEWHERE, NO_ANSWER, REFUSED, find_form, may_have_form

GH = "https://job-boards.greenhouse.io/acme/jobs/1"
LEVER = "https://jobs.lever.co/acme/123"


class Reply:
    def __init__(self, status=200, **headers):
        self.status_code = status
        self.headers = requests.structures.CaseInsensitiveDict({k.replace("_", "-"): v for k, v in headers.items()})

    def close(self):
        pass


def web(pages):
    """A pretend internet that records what was asked for."""
    def get(url, **kw):
        assert kw["allow_redirects"] is False and kw["timeout"]
        get.asked.append(url)
        page = pages.get(url, Reply(404))
        if isinstance(page, Exception):
            raise page
        return page
    get.asked = []
    return get


@pytest.mark.parametrize("headers,ok", [
    ({}, True),
    ({"x_frame_options": "DENY"}, False),
    ({"x_frame_options": "SAMEORIGIN"}, False),
    ({"x_frame_options": "DENY", "content_security_policy": "default-src 'self'; frame-ancestors *"}, True),
    ({"content_security_policy": "frame-ancestors 'self'"}, False),
    ({"content_security_policy": "frame-ancestors https:"}, False),
    ({"content_security_policy": "frame-ancestors *, frame-ancestors 'none'"}, False),
    ({"content_security_policy": "default-src 'self'"}, True),
])
def test_framing_rules(headers, ok):
    got = find_form(GH, web({GH: Reply(**headers)}))
    assert got == ({"url": GH, "reason": ""} if ok else {"url": None, "reason": REFUSED})


def test_short_link_is_followed_to_the_form():
    get = web({"https://grnh.se/x": Reply(302, location=GH), GH: Reply()})
    assert find_form("http://grnh.se/x", get)["url"] == GH
    assert get.asked[0] == "https://grnh.se/x"


@pytest.mark.parametrize("target", [
    "https://careers.acme.com/?gh_jid=1", "http://127.0.0.1:8765/api/profile", "http://192.168.1.1/", "file:///etc/passwd",
    "https://jobs.lever.co@evil.example/", "https://jobs.lever.co.evil.example/", "https://jobs.lever.co:8080/a/b", "//evil.example/x",
])
def test_never_follows_a_redirect_to_another_address(target):
    get = web({"https://grnh.se/x": Reply(302, location=target)})
    assert find_form("https://grnh.se/x", get) == {"url": None, "reason": ELSEWHERE}
    assert get.asked == ["https://grnh.se/x"]


def test_goes_straight_to_the_form_page():
    assert find_form(LEVER + "?lever-source=Indeed", web({
        LEVER + "?lever-source=Indeed": Reply(), LEVER + "/apply?lever-source=Indeed": Reply()}))["url"] == LEVER + "/apply?lever-source=Indeed"
    assert find_form(LEVER, web({LEVER: Reply()}))["url"] == LEVER      # no form page: show the listing
    assert find_form(LEVER, web({LEVER: Reply(), LEVER + "/apply": Reply(x_frame_options="DENY")}))["reason"] == REFUSED


def test_other_outcomes():
    assert find_form(GH, web({}))["reason"] == CLOSED
    closed = "https://job-boards.greenhouse.io/acme?error=true"
    assert find_form(GH, web({GH: Reply(302, location=closed), closed: Reply()}))["reason"] == CLOSED
    assert find_form(GH, web({GH: requests.Timeout()}))["reason"] == NO_ANSWER
    assert find_form(GH, web({GH: Reply(503)}))["reason"] == NO_ANSWER
    loop = web({GH: Reply(302, location=GH)})
    assert find_form(GH, loop)["reason"] == NO_ANSWER and len(loop.asked) <= 6


def test_only_known_form_sites_are_tried():
    assert all(map(may_have_form, (GH, LEVER, "https://acme.applytojob.com/apply/x", "https://grnh.se/x")))
    assert not any(map(may_have_form, ("", "https://www.indeed.com/viewjob?jk=1", "https://www.linkedin.com/jobs/view/1",
                                       "https://a.b.applytojob.com.evil.example/", "https://x.myworkdayjobs.com/1", "http://[bad")))


def test_server_checks_only_jobs_from_a_search(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from jobhunter.app.server import create_app
    from jobhunter.app.store import Store
    from tests.conftest import make_job
    from tests.test_applications import add
    monkeypatch.setattr("jobhunter.app.server.find_form", lambda link: {"url": link, "reason": ""})
    client = TestClient(create_app(tmp_path / "app.db"), base_url="http://127.0.0.1:8765")
    a, b = add(Store(tmp_path / "app.db"), "s1", make_job(apply_url=GH), make_job("Nurse"))
    assert [j["form"] for j in client.get("/api/searches/s1").json()["jobs"]] == [True, False]
    assert client.get(f"/api/searches/s1/jobs/{a}/form").json()["url"] == GH
    assert client.get("/api/searches/s1/jobs/nope/form").status_code == 404
    policy = client.get("/api/saved").headers["content-security-policy"]
    assert f"frame-src {forms.FRAME_SOURCES};" in policy and "linkedin" not in policy
