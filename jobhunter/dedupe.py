"""Duplicate removal, within a run and across runs.

Up to three keys per job:
  1. URL key: the job-board URL with tracking params stripped (keeps job IDs).
  2. Fuzzy key: normalized company + title + location; catches the same job
     posted on several sites.
  3. Text key: same title + location + full description; catches sites naming
     the company differently ("Amazon.com" vs "Amazon Data Services, Inc.").
A job is a duplicate if ANY key was already seen.

Across runs, every key ever written is stored in data/state.db (SQLite), so a
job you archived or deleted from the sheet doesn't come back.
"""
from __future__ import annotations

import hashlib
import re
import sqlite3
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit

from jobhunter.models import Job
from jobhunter.text import norm

# Query params that identify a job (everything else is tracking noise).
_ID_PARAMS = {"jk", "jl", "jobid", "job_id", "gh_jid", "id", "jobkey", "vjk"}

_COMPANY_SUFFIXES = {
    "inc", "incorporated", "llc", "llp", "ltd", "limited", "corp", "corporation",
    "co", "company", "plc", "lp", "the", "pc", "pllc",
}
_TITLE_SUBS = {"sr": "senior", "jr": "junior", "mgr": "manager", "assoc": "associate"}
MIN_TEXT = 500  # characters
_TITLE_NOISE = {"remote", "hybrid", "onsite"}


def url_key(url: str | None) -> str:
    if not url:
        return ""
    u = urlsplit(url.strip())
    host = u.netloc.lower().removeprefix("www.")
    path = u.path.rstrip("/")
    m = re.search(r"/jobs/view/(?:[^/]*?-)?(\d{6,})", path)  # LinkedIn
    if m:
        return f"linkedin.com/jobs/view/{m.group(1)}"
    params = sorted((k.lower(), v) for k, v in parse_qsl(u.query) if k.lower() in _ID_PARAMS)
    return f"{host}{path}" + (f"?{urlencode(params)}" if params else "")


def norm_company(name: str | None) -> str:
    words = [w for w in norm(name).split() if w not in _COMPANY_SUFFIXES]
    return " ".join(words)


def norm_title(title: str | None) -> str:
    words = [_TITLE_SUBS.get(w, w) for w in norm(title).split()]
    return " ".join(w for w in words if w not in _TITLE_NOISE)


def opening_key(title: str, company: str, location: str) -> str:
    return f"{norm_company(company)}|{norm_title(title)}|{norm(location)}"


def fuzzy_key(job: Job) -> str:
    return opening_key(job.title, job.company, job.location)


def text_key(job: Job) -> str:
    """Empty when the description is too short to identify a job."""
    d = norm(job.description)
    if len(d) < MIN_TEXT:
        return ""
    return f"{norm_title(job.title)}|{norm(job.location)}|{hashlib.sha1(d.encode()).hexdigest()}"


def keys(job: Job) -> list[str]:
    ks = ["f:" + fuzzy_key(job)]
    if job.job_url:
        ks.insert(0, "u:" + url_key(job.job_url))
    if t := text_key(job):
        ks.append("t:" + t)
    return ks


def make_job_id(job: Job) -> str:
    basis = url_key(job.job_url) or fuzzy_key(job)
    return hashlib.sha1(basis.encode()).hexdigest()[:12]


def quality(job: Job) -> tuple:
    """Higher is better: salary, then direct apply link, then description."""
    return (
        job.min_amount is not None or job.max_amount is not None,
        job.apply_url != job.job_url,
        len(job.description or "") > 0,
        len(job.description or ""),
    )


def dedupe_run(jobs: list[Job]) -> tuple[list[Job], int]:
    """Keep the best copy of each job. Returns (kept, number_removed)."""
    seen: set[str] = set()
    kept: list[Job] = []
    for job in sorted(jobs, key=quality, reverse=True):
        ks = keys(job)
        if any(k in seen for k in ks):
            continue
        seen.update(ks)
        job.job_id = make_job_id(job)
        kept.append(job)
    return kept, len(jobs) - len(kept)


class SeenStore:
    """Every job key ever written, so reruns only add new jobs."""

    def __init__(self, path: str | Path = "data/state.db") -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS seen ("
            " key TEXT PRIMARY KEY, job_id TEXT, category TEXT, first_seen TEXT)"
        )
        self.db.commit()

    def is_empty(self) -> bool:
        return self.db.execute("SELECT 1 FROM seen LIMIT 1").fetchone() is None

    def _has(self, key: str) -> bool:
        return self.db.execute("SELECT 1 FROM seen WHERE key = ?", (key,)).fetchone() is not None

    def filter_new(self, jobs: list[Job]) -> tuple[list[Job], int]:
        new = [j for j in jobs if not any(self._has(k) for k in keys(j))]
        return new, len(jobs) - len(new)

    def mark(self, jobs: list[Job]) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        self.db.executemany(
            "INSERT OR IGNORE INTO seen (key, job_id, category, first_seen) VALUES (?, ?, ?, ?)",
            [(k, j.job_id, j.category, now) for j in jobs for k in keys(j)],
        )
        self.db.commit()

    def close(self) -> None:
        self.db.close()
