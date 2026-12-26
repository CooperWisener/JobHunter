"""JobSpy source: read-only searches of public job boards. No logins, no applying.

Each site is queried in its own scrape_jobs() call, so one site failing or being
rate-limited never affects the others. A site that keeps returning 429 is
skipped for the rest of the run.
"""
from __future__ import annotations

import logging
import math
import threading
import time
from collections.abc import Callable
from datetime import date, datetime

import pandas as pd
from jobspy import scrape_jobs

from jobhunter.config import Category, Settings
from jobhunter.models import Job
from jobhunter.runlog import RunStats

log = logging.getLogger("jobspy_src")

SOURCE_NAMES = {
    "indeed": "Indeed",
    "linkedin": "LinkedIn",
    "zip_recruiter": "ZipRecruiter",
    "glassdoor": "Glassdoor",
    "google": "Google Jobs",
}
REMOTE = "Remote"
RATE_LIMIT_WAIT = 60  # seconds; LinkedIn 429s typically clear within a minute
MAX_CONSECUTIVE_FAILURES = 3  # then skip that site for the rest of the run


def _clean(v):
    """pandas NaN/NaT -> None."""
    if v is None:
        return None
    if isinstance(v, float) and math.isnan(v):
        return None
    if v is pd.NaT:
        return None
    return v


def _to_date(v) -> date | None:
    v = _clean(v)
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    try:
        return pd.to_datetime(v).date()
    except (ValueError, TypeError):
        return None


def _location(raw: str | None, is_remote: bool) -> str:
    if is_remote:
        return REMOTE
    if not raw:
        return ""
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    if parts and parts[-1].upper() in {"USA", "US", "UNITED STATES"}:
        parts = parts[:-1]
    return ", ".join(parts)


def _searches(settings: Settings) -> list[tuple[str, int | None, bool]]:
    """(location string, radius, is_remote) for each search to run."""
    out: list[tuple[str, int | None, bool]] = []
    if settings.remote in ("yes", "no"):
        out += [(loc.name, loc.radius, False) for loc in settings.locations]
    if settings.remote in ("yes", "only"):
        out.append(("United States", None, True))
    return out


def count_searches(settings: Settings) -> int:
    """How many searches one term needs on each site."""
    return len(_searches(settings))


def _pause(seconds: float, cancel: threading.Event | None) -> None:
    """Sleep, but wake up at once if the user cancels."""
    if cancel:
        cancel.wait(seconds)
    else:
        time.sleep(seconds)


def _is_rate_limited(err: str) -> bool:
    e = err.lower()
    return "429" in e or "rate" in e or "blocked" in e


def _scrape_one(site: str, term: str, location: str, radius: int | None, remote: bool,
                settings: Settings) -> tuple[pd.DataFrame | None, str | None]:
    kwargs = dict(
        site_name=[site],
        search_term=term,
        location=location,
        is_remote=remote,
        job_type=settings.job_type,
        results_wanted=settings.results_for(site),
        hours_old=settings.posted_within_days * 24,
        country_indeed="usa",
        fetch_description=settings.fetch_description,
        description_format="markdown",
        verbose=0,
    )
    if radius is not None:
        kwargs["distance"] = radius
    if site == "google":
        where = "remote" if remote else f"near {location}"
        kwargs["google_search_term"] = f"{term} jobs {where} since last week"
    try:
        df = scrape_jobs(**kwargs)
    except Exception as e:  # never let one site crash the run
        return None, f"{type(e).__name__}: {e}"
    for w in (df.attrs.get("warnings") or {}).get(site) or []:
        log.warning("[%s] %s", site, w)
    err = (df.attrs.get("errors") or {}).get(site)
    return df, (str(err) if err else None)


def search_category(cat: Category, settings: Settings, stats: RunStats,
                    blocked: set[str], on_search: Callable[[str, int, str | None], None] | None = None,
                    cancel: threading.Event | None = None,
                    on_wait: Callable[[str], None] | None = None) -> list[Job]:
    """Run every search for this category. `on_search(site, jobs_found, error)` is called
    after each one, and `on_wait(site)` before the long pause when a site refuses us;
    setting `cancel` stops before the next one."""
    jobs: list[Job] = []
    consecutive_fail: dict[str, int] = {}
    for term in cat.search_terms:
        for location, radius, remote in _searches(settings):
            label = REMOTE if remote else location
            for site in settings.sites:
                if cancel and cancel.is_set():
                    return jobs
                if site in blocked:
                    if on_search:
                        on_search(site, 0, None)
                    continue
                df, err = _scrape_one(site, term, location, radius, remote, settings)
                stats.searches[site] += 1
                if err and _is_rate_limited(err):
                    log.warning("%s rate-limited (%s); waiting %ss and retrying once", site, err, RATE_LIMIT_WAIT)
                    if on_wait:
                        on_wait(site)
                    _pause(RATE_LIMIT_WAIT, cancel)
                    if cancel and cancel.is_set():
                        return jobs
                    df, err = _scrape_one(site, term, location, radius, remote, settings)
                    if err and _is_rate_limited(err):
                        log.error("%s still rate-limited; skipping it for the rest of this run", site)
                        blocked.add(site)
                if err:
                    stats.errors[site].append(err)
                    log.error("[%s] '%s' @ %s: %s", site, term, label, err)
                    consecutive_fail[site] = consecutive_fail.get(site, 0) + 1
                    if consecutive_fail[site] >= MAX_CONSECUTIVE_FAILURES and site not in blocked:
                        log.error("%s failed %d times in a row; skipping it for the rest of this run",
                                  site, MAX_CONSECUTIVE_FAILURES)
                        blocked.add(site)
                else:
                    consecutive_fail[site] = 0
                n = 0 if df is None else len(df)
                stats.found[site] += n
                log.info("[%s] '%s' @ %s -> %d jobs", site, term, label, n)
                if df is not None:
                    jobs += [_to_job(r, cat, term, label) for r in df.to_dict("records")]
                if on_search:
                    on_search(site, n, err)
                _pause(settings.pause_for(site), cancel)
    return jobs


def _to_job(r: dict, cat: Category, term: str, search_location: str) -> Job:
    r = {k: _clean(v) for k, v in r.items()}
    is_remote = bool(r.get("is_remote")) or (search_location == REMOTE and not r.get("location"))
    job_url = r.get("job_url") or ""
    site = r.get("site") or ""
    return Job(
        title=(r.get("title") or "").strip(),
        company=(r.get("company") or "").strip(),
        location=_location(r.get("location"), is_remote),
        is_remote=is_remote,
        date_posted=_to_date(r.get("date_posted")),
        source=SOURCE_NAMES.get(site, site),
        job_url=job_url,
        apply_url=r.get("job_url_direct") or job_url,
        min_amount=r.get("min_amount"),
        max_amount=r.get("max_amount"),
        interval=r.get("interval"),
        currency=r.get("currency"),
        salary_source=r.get("salary_source"),
        job_level=r.get("job_level"),
        job_type=r.get("job_type"),
        description=r.get("description") or "",
        search_category=cat.tab,
        search_term=term,
        search_location=search_location,
    )
