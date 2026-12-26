"""Company job boards via public, no-login APIs: Greenhouse, Lever, Ashby.

These return ALL of a company's openings, so we keep only jobs in one of your
configured metros (by place name, see `match:` in config.yaml) or US-remote,
then categorization decides relevance like any other job.

Field names verified against official docs + live boards (Dec 2026):
  Greenhouse  GET boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true
  Lever       GET api.lever.co/v0/postings/{slug}?mode=json   (createdAt = epoch ms)
  Ashby       GET api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true
"""
from __future__ import annotations

import html
import logging
import re
import time
from datetime import date, datetime, timezone

import requests
from bs4 import BeautifulSoup

from jobhunter.config import Settings, TargetCompany
from jobhunter.models import Job
from jobhunter.runlog import RunStats

log = logging.getLogger("ats_src")
TIMEOUT = 30
PAUSE = 1.0
HEADERS = {"User-Agent": "job-hunter/1.0 (personal job search; read-only)"}

_FOREIGN = re.compile(
    r"\b(canada|uk|united kingdom|england|london|ireland|europe|emea|germany|france|spain|"
    r"netherlands|poland|portugal|india|australia|mexico|brazil|latam|apac|japan|singapore|"
    r"israel|philippines|argentina|colombia|toronto|vancouver)\b", re.I)
_US = re.compile(r"\b(united states|usa|u\.s\.|us)\b", re.I)


def _html_to_text(s: str | None) -> str:
    if not s:
        return ""
    return BeautifulSoup(html.unescape(s), "html.parser").get_text("\n").strip()


def _iso_date(s: str | None) -> date | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).date()
    except ValueError:
        return None


def _ms_date(ms) -> date | None:
    try:
        return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).date()
    except (TypeError, ValueError):
        return None


def us_remote(location_text: str) -> bool:
    """Remote and not restricted to another country."""
    t = location_text or ""
    if "remote" not in t.lower() and "anywhere" not in t.lower():
        return False
    return bool(_US.search(t)) or not _FOREIGN.search(t)


def match_metro(location_text: str, settings: Settings) -> str | None:
    t = (location_text or "").lower()
    for loc in settings.locations:
        for term in loc.match_terms:
            if re.search(r"\b" + re.escape(term.lower()) + r"\b", t):
                return loc.name
    return None


def _place(job_loc_text: str, workplace_remote: bool, settings: Settings) -> tuple[str, bool] | None:
    """Return (search_location, is_remote) if this job is in scope, else None.
    The remote yes/no/only setting is applied later in filters.py."""
    text = job_loc_text or ""
    remote = us_remote(text) or (workplace_remote and (not _FOREIGN.search(text) or bool(_US.search(text))))
    metro = match_metro(text, settings)
    if metro:
        return metro, remote
    if remote:
        return "Remote", True
    return None


def _display_location(text: str, metro: str, is_remote: bool) -> str:
    if is_remote:
        return "Remote"
    # Prefer the job's own "City, ST" if it looks like one, else the metro name.
    first = (text or "").split(";")[0].split("|")[0].strip()
    return first if re.fullmatch(r"[A-Za-z .'-]+, [A-Z]{2}", first) else metro


# ---- per-ATS fetch + normalize ------------------------------------------------

def _greenhouse(c: TargetCompany) -> list[dict]:
    r = requests.get(f"https://boards-api.greenhouse.io/v1/boards/{c.slug}/jobs",
                     params={"content": "true"}, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    out = []
    for j in r.json().get("jobs", []):
        out.append(dict(
            title=j.get("title"), loc=(j.get("location") or {}).get("name", ""), remote=False,
            posted=_iso_date(j.get("first_published") or j.get("updated_at")),
            url=j.get("absolute_url"), apply=j.get("absolute_url"),
            desc=_html_to_text(j.get("content")), job_type=None, salary=None,
        ))
    return out


_LEVER_INTERVAL = {"per-year-salary": "yearly", "per-month-salary": "monthly",
                   "per-week-salary": "weekly", "per-day-wage": "daily", "per-hour-wage": "hourly"}


def _lever(c: TargetCompany) -> list[dict]:
    r = requests.get(f"https://api.lever.co/v0/postings/{c.slug}", params={"mode": "json"},
                     headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    out = []
    for j in r.json():
        cats = j.get("categories") or {}
        locs = cats.get("allLocations") or [cats.get("location") or ""]
        sr = j.get("salaryRange") or None
        salary = None
        if sr and (sr.get("min") or sr.get("max")):
            salary = (sr.get("min"), sr.get("max"), _LEVER_INTERVAL.get(sr.get("interval"), "yearly"),
                      sr.get("currency"))
        out.append(dict(
            title=j.get("text"), loc="; ".join(l for l in locs if l),
            remote=j.get("workplaceType") == "remote",
            posted=_ms_date(j.get("createdAt")),
            url=j.get("hostedUrl"), apply=j.get("applyUrl") or j.get("hostedUrl"),
            desc=j.get("descriptionPlain") or _html_to_text(j.get("description")),
            job_type=(cats.get("commitment") or None), salary=salary,
        ))
    return out


_ASHBY_INTERVAL = {"1 YEAR": "yearly", "1 MONTH": "monthly", "1 WEEK": "weekly",
                   "1 DAY": "daily", "1 HOUR": "hourly"}


def _ashby_salary(comp: dict | None):
    for c in (comp or {}).get("summaryComponents") or []:
        if c.get("compensationType") == "Salary" and (c.get("minValue") or c.get("maxValue")):
            return (c.get("minValue"), c.get("maxValue"),
                    _ASHBY_INTERVAL.get(c.get("interval"), "yearly"), c.get("currencyCode"))
    return None


def _ashby(c: TargetCompany) -> list[dict]:
    r = requests.get(f"https://api.ashbyhq.com/posting-api/job-board/{c.slug}",
                     params={"includeCompensation": "true"}, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    out = []
    for j in r.json().get("jobs", []):
        if j.get("isListed") is False:
            continue
        locs = [j.get("location") or ""] + [s.get("location", "") for s in j.get("secondaryLocations") or []]
        out.append(dict(
            title=j.get("title"), loc="; ".join(l for l in locs if l),
            remote=j.get("workplaceType") == "Remote",
            posted=_iso_date(j.get("publishedAt")),
            url=j.get("jobUrl"), apply=j.get("applyUrl") or j.get("jobUrl"),
            desc=j.get("descriptionPlain") or _html_to_text(j.get("descriptionHtml")),
            job_type=j.get("employmentType"), salary=_ashby_salary(j.get("compensation")),
        ))
    return out


FETCHERS = {"greenhouse": _greenhouse, "lever": _lever, "ashby": _ashby}
SOURCE_NAMES = {"greenhouse": "Greenhouse", "lever": "Lever", "ashby": "Ashby"}


def _job_type(raw: str | None) -> str | None:
    """Normalize to JobSpy's vocabulary so filters.job_type works the same."""
    if not raw:
        return None
    t = raw.lower().replace("-", "").replace(" ", "")
    for key, val in (("fulltime", "fulltime"), ("permanent", "fulltime"), ("parttime", "parttime"),
                     ("contract", "contract"), ("temporary", "temporary"), ("temp", "temporary"),
                     ("intern", "internship")):
        if key in t:
            return val
    return None


def fetch_companies(companies: list[TargetCompany], settings: Settings, stats: RunStats) -> list[Job]:
    jobs: list[Job] = []
    for c in companies:
        site = c.ats
        stats.searches[site] += 1
        try:
            raw = FETCHERS[site](c)
        except Exception as e:  # one company failing never stops the run
            msg = f"{c.name} ({c.slug}): {type(e).__name__}: {e}"
            stats.errors[site].append(msg)
            log.error("[%s] %s", site, msg)
            time.sleep(PAUSE)
            continue
        kept = 0
        for r in raw:
            placed = _place(r["loc"], r["remote"], settings)
            if not placed or not r.get("title") or not r.get("url"):
                continue
            metro, is_remote = placed
            sal = r["salary"] or (None, None, None, None)
            jobs.append(Job(
                title=r["title"].strip(), company=c.name,
                location=_display_location(r["loc"], metro, is_remote), is_remote=is_remote,
                date_posted=r["posted"], source=SOURCE_NAMES[site],
                job_url=r["url"], apply_url=r["apply"] or r["url"],
                min_amount=sal[0], max_amount=sal[1], interval=sal[2], currency=sal[3],
                salary_source="direct_data" if r["salary"] else None,
                job_type=_job_type(r["job_type"]), description=r["desc"] or "",
                search_category="", search_term=f"{c.name} board", search_location=metro,
            ))
            kept += 1
        stats.found[site] += kept
        log.info("[%s] %s: %d openings, %d in your locations/remote", site, c.name, len(raw), kept)
        time.sleep(PAUSE)
    return jobs
