"""Trial: find an employer's own application form that can be shown inside the app.

Only reads where a link leads and whether that page may be shown in a frame. It never fills in or sends anything.
"""
from __future__ import annotations

import re
from urllib.parse import urljoin, urlsplit, urlunsplit

import requests

SITES = ("job-boards.greenhouse.io", "boards.greenhouse.io", "job-boards.eu.greenhouse.io", "boards.eu.greenhouse.io",
         "jobs.lever.co", "jobs.eu.lever.co", "jobs.ashbyhq.com", "apply.workable.com")
FRAME_SOURCES = " ".join(f"https://{h}" for h in SITES) + " https://*.applytojob.com"
_SHORT_LINKS = ("grnh.se",)         # Greenhouse's link shortener: followed, but never shown
_MAX_STEPS = 6

ELSEWHERE = "This employer keeps its form on its own website."
REFUSED = "This employer doesn't allow its form to be shown inside another page."
CLOSED = "This listing looks closed."
NO_ANSWER = "The employer's form didn't answer."


def _https(url: str) -> str | None:
    """The address over HTTPS if it's on one of the known form sites, otherwise None."""
    try:
        u = urlsplit(url)
        host, port = (u.hostname or "").lower(), u.port
    except ValueError:
        return None
    known = host in SITES or host in _SHORT_LINKS or re.fullmatch(r"[a-z0-9-]+\.applytojob\.com", host)
    if not known or u.scheme not in ("http", "https") or port not in (None, 80, 443) or "@" in u.netloc:
        return None
    return urlunsplit(("https", host, u.path, u.query, ""))


def may_have_form(link: str) -> bool:
    return _https(link) is not None


def _form_address(url: str) -> str:
    """Lever, Ashby and Workable keep the form one page past the listing."""
    u = urlsplit(url)
    path = u.path.rstrip("/")
    end = {"jobs.lever.co": "/apply", "jobs.eu.lever.co": "/apply", "jobs.ashbyhq.com": "/application",
           "apply.workable.com": "/apply"}.get(u.hostname)
    if not end or path.endswith(end) or len(path.strip("/").split("/")) < 2:
        return url
    return urlunsplit((u.scheme, u.netloc, path + end, u.query, ""))


def _may_frame(headers) -> bool:
    """Whether the browser will let this app (an http:// page) show the page, going by its own rules."""
    allowed = re.findall(r"frame-ancestors([^;,]*)", headers.get("content-security-policy", ""), re.I)
    if allowed:         # when present, browsers ignore the older X-Frame-Options
        return all({"*", "http:"} & set(a.lower().split()) for a in allowed)
    return not headers.get("x-frame-options")


def find_form(link: str, get=requests.get) -> dict:
    """{"url": address to show, "reason": ""}, or {"url": None, "reason": why not}."""
    url, shown = link, None
    try:
        for _ in range(_MAX_STEPS):
            url = _https(url)       # checked again after every redirect, so it can't be led to other addresses
            if not url:
                return _no(ELSEWHERE)
            r = get(url, headers={"User-Agent": "Mozilla/5.0 (compatible; JobHunter)"},
                    timeout=(4, 6), allow_redirects=False, stream=True)
            r.close()               # only the headers matter
            if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("location"):
                url = urljoin(url, r.headers["location"])
                continue
            if shown and r.status_code != 200:
                return {"url": shown, "reason": ""}         # no separate form page; the listing will do
            if r.status_code in (404, 410) or "error=true" in urlsplit(url).query:
                return _no(CLOSED)
            if r.status_code != 200:
                return _no(NO_ANSWER)
            if not _may_frame(r.headers) or urlsplit(url).hostname in _SHORT_LINKS:
                return _no(REFUSED)
            if shown or _form_address(url) == url:
                return {"url": url, "reason": ""}
            shown, url = url, _form_address(url)
    except requests.RequestException:
        pass
    return _no(NO_ANSWER)


def _no(reason: str) -> dict:
    return {"url": None, "reason": reason}
