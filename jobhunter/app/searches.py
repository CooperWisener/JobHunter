"""Runs searches in the background, one at a time, and reports progress."""
from __future__ import annotations

import logging
import threading
import uuid
from dataclasses import asdict, dataclass, field

from jobhunter.app.store import Store
from jobhunter.matching import matched_spans
from jobhunter.models import Job
from jobhunter.salary import annual_range, salary_text
from jobhunter.search import Progress, SearchRequest, search_once

log = logging.getLogger("app")


class Busy(Exception):
    """A search is already running."""


def job_row(job: Job) -> dict:
    """What the page and the downloads need for one job."""
    pay = annual_range(job.min_amount, job.max_amount, job.interval)
    link = job.apply_url or job.job_url
    return {
        "id": job.job_id, "match": round(job.match_score), "title": job.title,
        "marks": matched_spans(job.category, job.title) if job.category else [], "company": job.company,
        "location": job.location, "level": job.level, "level_reason": job.level_basis,
        "experience": job.experience_needed,
        "pay": salary_text(job.min_amount, job.max_amount, job.interval, job.currency, job.salary_source),
        "pay_sort": pay[1] if pay else None,
        "date_posted": job.date_posted.isoformat() if job.date_posted else None,
        "date_collected": job.date_collected.isoformat() if job.date_collected else None,
        "source": job.source, "description": job.description,
        "link": link if link.lower().startswith(("http://", "https://")) else "",
    }


@dataclass
class _Running:
    id: str
    request: SearchRequest
    progress: Progress = field(default_factory=Progress)
    cancel: threading.Event = field(default_factory=threading.Event)
    error: str | None = None
    thread: threading.Thread | None = None


class SearchManager:
    def __init__(self, store: Store, search=search_once) -> None:
        self.store, self._search = store, search
        self._lock = threading.Lock()
        self._current: _Running | None = None     # the running search, or the last one if it failed

    def start(self, request: SearchRequest) -> str:
        with self._lock:
            if self._current and self._current.thread.is_alive():
                raise Busy
            run = _Running(uuid.uuid4().hex[:12], request)
            run.thread = threading.Thread(target=self._run, args=(run,), daemon=True)
            self._current = run
            run.thread.start()
            return run.id

    def _run(self, run: _Running) -> None:
        try:
            result = self._search(run.request, run.progress, run.cancel)
            summary = {"status": "cancelled" if run.cancel.is_set() else "done", "count": len(result.jobs),
                       "found": result.found, "hidden": result.hidden, "problems": run.progress.problems,
                       "searched": run.progress.searched or run.request.title}
            self.store.add_search(run.id, run.request.model_dump(), summary, [job_row(j) for j in result.jobs])
        except Exception:
            log.exception("Search failed")
            run.error = "The search failed. The newest file in the logs folder has the details."

    def get(self, search_id: str) -> dict | None:
        """Status of a search, with its jobs once it has finished."""
        if finished := self.store.search(search_id):
            return finished
        run = self._current
        if not run or run.id != search_id:
            return None
        base = {"id": run.id, "request": run.request.model_dump(), "progress": asdict(run.progress)}
        if run.error:
            return base | {"status": "failed", "error": run.error}
        return base | {"status": "cancelling" if run.cancel.is_set() else "running"}

    def running_id(self) -> str | None:
        run = self._current
        return run.id if run and run.thread.is_alive() else None

    def stop(self, search_id: str) -> bool:
        run = self._current
        if not run or run.id != search_id or not run.thread.is_alive():
            return False
        run.cancel.set()
        return True
