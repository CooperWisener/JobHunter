"""Filters: each returns a reason string if the job should be dropped, else None.

To add a filter: add a setting in config.py `Settings`, write a function here
with the same signature, and append it to FILTERS.
"""
from __future__ import annotations

from datetime import date

from jobhunter.config import Settings
from jobhunter.experience import years_needed
from jobhunter.models import Job
from jobhunter.salary import annual_range
from jobhunter.sources.ats_src import match_metro
from jobhunter.text import has_phrase, norm


def title_excludes(job: Job, s: Settings) -> str | None:
    t = norm(job.title)
    for kw in s.exclude_title_keywords:
        if has_phrase(t, kw):
            return f"title contains '{kw}'"
    return None


def max_experience(job: Job, s: Settings) -> str | None:
    if s.max_years_experience is None:
        return None
    req = years_needed(job.description)
    if req and not req.preferred and req.low > s.max_years_experience:
        return f"requires > {s.max_years_experience} yrs"
    return None


def level(job: Job, s: Settings) -> str | None:
    if job.level and job.level not in s.levels:
        return f"level '{job.level}'"
    return None


def posted_within(job: Job, s: Settings, today: date | None = None) -> str | None:
    if job.date_posted is None:
        return None
    age = ((today or date.today()) - job.date_posted).days
    return f"older than {s.posted_within_days} days" if age > s.posted_within_days else None


def min_salary(job: Job, s: Settings) -> str | None:
    pay = annual_range(job.min_amount, job.max_amount, job.interval)
    if s.min_salary and pay and pay[1] < s.min_salary:
        return f"pays under ${s.min_salary:,}"
    return None


def remote_setting(job: Job, s: Settings) -> str | None:
    if s.remote == "no" and job.is_remote:
        return "remote (remote: no)"
    if s.remote == "only" and not job.is_remote:
        return "not remote (remote: only)"
    return None


def outside_area(job: Job, s: Settings) -> str | None:
    # LinkedIn ignores "remote only", so its remote search returns on-site jobs anywhere in the US.
    if job.search_location == "Remote" and not job.is_remote and not match_metro(job.location, s):
        return "on-site outside your cities"
    return None


def job_type(job: Job, s: Settings) -> str | None:
    # Only drop when the board explicitly says a different type ("other" = unspecified).
    jt = (job.job_type or "").replace("-", "").lower()
    if s.job_type and jt and jt != "other" and s.job_type not in jt:
        return f"job type '{job.job_type}'"
    return None


FILTERS = [title_excludes, remote_setting, outside_area, job_type, posted_within, max_experience, min_salary, level]


def drop_reason(job: Job, s: Settings) -> str | None:
    for f in FILTERS:
        reason = f(job, s)
        if reason:
            return reason
    return None
