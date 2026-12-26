"""One search for any job titles, as the web app runs it.

Unlike run.py, this doesn't use config.yaml's categories or remember past jobs:
titles are matched by similarity (matching.py), and a repeated search shows everything.
"""
from __future__ import annotations

import logging
import re
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from jobhunter.config import Category, SearchLocation, Settings, SiteOverride
from jobhunter.dedupe import dedupe_run
from jobhunter.filters import drop_reason
from jobhunter.levels import ENTRY, LIKELY_ENTRY, LIKELY_EXPERIENCED, MID, SENIOR, UNCLEAR
from jobhunter.matching import CLOSENESS, fix_spelling, title_match
from jobhunter.models import Job
from jobhunter.pipeline import set_levels
from jobhunter.runlog import RunStats
from jobhunter.sources.jobspy_src import count_searches, search_category

log = logging.getLogger("search")

STATES = set("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY "
             "NC ND OH OK OR PA PR RI SC SD TN TX UT VT VA WA WV WI WY".split())
LEVEL_CHOICES = {"entry": [ENTRY, LIKELY_ENTRY], "mid": [MID, LIKELY_EXPERIENCED],
                 "senior": [SENIOR, LIKELY_EXPERIENCED]}
MAX_TITLES = MAX_CITIES = 5
LINKEDIN_LIMITS = SiteOverride(pause_seconds=10, results_per_site=15)


class SearchRequest(BaseModel):
    """What the form sends. The limits keep one search small enough not to get blocked."""
    titles: list[str]
    cities: list[str] = Field(default_factory=list)
    radius: int = Field(25, ge=5, le=100)
    remote: Literal["yes", "no", "only"] = "yes"
    levels: list[Literal["entry", "mid", "senior"]] = Field(default_factory=lambda: list(LEVEL_CHOICES), min_length=1)
    include_unclear: bool = True
    posted_within_days: int = Field(14, ge=1, le=30)
    job_type: Literal["fulltime", "parttime", "contract", "temporary", "internship"] | None = None
    min_salary: int | None = Field(None, ge=0, le=1_000_000)
    exclude_words: list[str] = Field(default_factory=list, max_length=20)
    sites: list[Literal["indeed", "glassdoor", "linkedin"]] = Field(
        default_factory=lambda: ["indeed", "glassdoor"], min_length=1)
    closeness: Literal["close", "similar", "broad"] = "similar"
    results_per_search: int = Field(25, ge=10, le=50)

    @field_validator("titles")
    @classmethod
    def _titles(cls, v):
        out: dict[str, str] = {}
        for title in (" ".join(t.split()) for t in v):
            if not re.search(r"[a-z]{2}", title, re.I) or len(title) > 80:
                raise ValueError(f"'{title[:60]}' isn't a job title we can search for.")
            out.setdefault(title.lower(), title)
        if not out:
            raise ValueError("Add at least one job title.")
        if len(out) > MAX_TITLES:
            raise ValueError(f"Search up to {MAX_TITLES} job titles at a time.")
        return list(out.values())

    @field_validator("cities")
    @classmethod
    def _cities(cls, v):
        out = []
        for city in v:
            m = re.fullmatch(r"\s*([^,]{2,60}?)\s*,\s*([A-Za-z]{2})\s*", city)
            if not m or m.group(2).upper() not in STATES:
                raise ValueError(f"Write the city as 'City, ST', for example 'Chicago, IL' (got '{city[:60]}').")
            out.append(f"{m.group(1)}, {m.group(2).upper()}")
        out = list(dict.fromkeys(out))
        if len(out) > MAX_CITIES:
            raise ValueError(f"Search up to {MAX_CITIES} cities at a time.")
        return out

    @field_validator("levels", "sites")
    @classmethod
    def _unique(cls, v):
        return list(dict.fromkeys(v))

    @field_validator("exclude_words")
    @classmethod
    def _words(cls, v):
        return list(dict.fromkeys(w.strip()[:40] for w in v if w.strip()))

    @model_validator(mode="after")
    def _somewhere(self):
        if self.remote != "only" and not self.cities:
            raise ValueError("Add at least one city, or choose remote only.")
        return self

    def searched(self) -> list[str]:
        """The titles as sent to the job sites, with spelling fixed."""
        out: dict[str, str] = {}
        for title in map(fix_spelling, self.titles):
            out.setdefault(title.lower(), title)
        return list(out.values())

    def settings(self) -> Settings:
        levels = [lvl for choice in self.levels for lvl in LEVEL_CHOICES[choice]]
        return Settings(
            sites=self.sites, site_overrides={"linkedin": LINKEDIN_LIMITS},
            locations=[] if self.remote == "only" else [SearchLocation(name=c, radius=self.radius) for c in self.cities],
            remote=self.remote, job_type=self.job_type, posted_within_days=self.posted_within_days,
            results_per_site=self.results_per_search, exclude_title_keywords=self.exclude_words,
            levels=list(dict.fromkeys(levels + ([UNCLEAR] if self.include_unclear else []))),
            min_salary=self.min_salary,
        )


@dataclass
class Progress:
    """Updated while a search runs."""
    searched: list[str] = field(default_factory=list)       # the titles as sent, with spelling fixed
    total: int = 0                                          # searches to run, over all sites
    done: int = 0
    found: int = 0                                          # raw listings, before any filtering
    problems: dict[str, str] = field(default_factory=dict)  # site -> what went wrong
    waiting: list[str] = field(default_factory=list)        # sites that refused us and will be tried again


@dataclass
class SearchResult:
    jobs: list[Job]
    found: int
    hidden: dict[str, int]      # why listings were left out -> how many


def _reason_group(reason: str) -> str:
    """Turn a filter's log message into something to show on the page."""
    for start, label in (("level", "different experience level"), ("title contains", "excluded word"),
                         ("job type", "different job type"), ("older", "posted too long ago"),
                         ("pays", "pay below your minimum")):
        if reason.startswith(start):
            return label
    return "outside your locations"


def pick_jobs(raw: list[Job], req: SearchRequest, settings: Settings) -> SearchResult:
    """Match titles, set levels, filter and remove duplicates. Best matches first, then newest.
    Each job counts towards the one searched title it fits best."""
    searched = req.searched()
    by_title = {t: settings.model_copy(update={"searched_title": t}) for t in searched}
    hidden: Counter[str] = Counter()
    matched: list[Job] = []
    for job in raw:
        job.category = max(searched, key=lambda t: title_match(t, job.title))
        job.match_score = title_match(job.category, job.title)
        job.date_collected = date.today()
        if job.match_score >= CLOSENESS[req.closeness]:
            matched.append(job)
        else:
            hidden["title not close enough"] += 1
    set_levels(matched, lambda j: by_title[j.category])
    kept: list[Job] = []
    for job in matched:
        if reason := drop_reason(job, settings):
            hidden[_reason_group(reason)] += 1
        else:
            kept.append(job)
    jobs, dupes = dedupe_run(kept)
    if dupes:
        hidden["duplicate"] += dupes
    jobs.sort(key=lambda j: (-j.match_score, -(j.date_posted.toordinal() if j.date_posted else 0)))
    return SearchResult(jobs, len(raw), dict(hidden))


def search_once(req: SearchRequest, progress: Progress | None = None,
                cancel: threading.Event | None = None) -> SearchResult:
    """Search every chosen site at the same time (one thread each, at the normal pace).
    One site failing doesn't stop the others. If cancelled, returns what was found so far."""
    settings, progress = req.settings(), progress or Progress()
    progress.searched = req.searched()
    cat = Category(tab="Web search", search_terms=progress.searched)
    progress.total = count_searches(settings) * len(progress.searched) * len(req.sites)
    lock = threading.Lock()

    def on_search(site: str, n: int, err: str | None) -> None:
        with lock:
            progress.done += 1
            progress.waiting = [s for s in progress.waiting if s != site]
            progress.found += n
            if err:
                blocked = "429" in err or "blocked" in err.lower()
                progress.problems[site] = "blocked us for now" if blocked else "had an error"

    def on_wait(site: str) -> None:
        with lock:
            progress.waiting = [*progress.waiting, site]

    def one_site(site: str) -> list[Job]:
        try:
            return search_category(cat, settings.model_copy(update={"sites": [site]}), RunStats(), set(),
                                   on_search, cancel, on_wait)
        except Exception:
            log.exception("%s failed", site)
            with lock:
                progress.problems[site] = "had an error"
            return []

    with ThreadPoolExecutor(max_workers=len(req.sites)) as pool:
        raw = [job for jobs in pool.map(one_site, req.sites) for job in jobs]
    return pick_jobs(raw, req, settings)
