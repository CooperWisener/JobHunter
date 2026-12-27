"""Saved and recent searches, and the application profile. Kept in data/app.db on this computer,
with resume files beside it in data/resumes."""
from __future__ import annotations

import json
import re
import shutil
import sqlite3
import uuid
from contextlib import closing
from datetime import date, datetime
from pathlib import Path

from jobhunter.app.applied import Finder, already_listed, opening_of
from jobhunter.dedupe import norm_company
from jobhunter.degrees import degree_needed

KEEP_SEARCHES = 20
MAX_RESUMES = 5


class Store:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.resume_dir = (self.path.parent / "resumes").resolve()
        with closing(self._open()) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS saved ("
                       " id INTEGER PRIMARY KEY, title TEXT UNIQUE COLLATE NOCASE, request TEXT, saved_at TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS searches ("
                       " id TEXT PRIMARY KEY, request TEXT, finished_at TEXT, summary TEXT, jobs TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS profile (id INTEGER PRIMARY KEY CHECK (id = 1), data TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS resumes ("
                       " id TEXT PRIMARY KEY, name TEXT, size INTEGER, added_at TEXT, is_default INTEGER)")
            # Applications keep their own copy of the job, because old searches are cleared out.
            db.execute("CREATE TABLE IF NOT EXISTS applications ("
                       " id TEXT PRIMARY KEY, opening TEXT, title TEXT, company TEXT, location TEXT, link TEXT,"
                       " source TEXT, applied_on TEXT, notes TEXT, batch TEXT)")
            if "batch" not in {c["name"] for c in db.execute("PRAGMA table_info(applications)")}:
                db.execute("ALTER TABLE applications ADD COLUMN batch TEXT")      # which import it came from
            # What the person said when a listing might have been one they'd applied to.
            db.execute("CREATE TABLE IF NOT EXISTS same_job ("
                       " application_id TEXT, job_id TEXT, opening TEXT, same INTEGER, PRIMARY KEY (application_id, job_id))")
            db.execute("CREATE TABLE IF NOT EXISTS flagged (id TEXT PRIMARY KEY, opening TEXT, reason TEXT, flagged_on TEXT)")

    def _open(self) -> sqlite3.Connection:
        # A connection per call: requests and searches run on different threads.
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA secure_delete = ON")      # deleted details are overwritten, not just unlinked
        return db

    def saved(self) -> list[dict]:
        with closing(self._open()) as db:
            rows = db.execute("SELECT id, title, request FROM saved ORDER BY title COLLATE NOCASE").fetchall()
        return [{"id": r["id"], "title": r["title"], "request": json.loads(r["request"])} for r in rows]

    def save(self, request: dict) -> None:
        """Save job titles with their cities and filters. Saving the same titles again updates the rest."""
        with closing(self._open()) as db, db:
            db.execute("INSERT INTO saved (title, request, saved_at) VALUES (?, ?, ?) "
                       "ON CONFLICT(title) DO UPDATE SET title = excluded.title, request = excluded.request",
                       (", ".join(request["titles"]), json.dumps(request), _now()))

    def delete_saved(self, saved_id: int) -> bool:
        with closing(self._open()) as db, db:
            return db.execute("DELETE FROM saved WHERE id = ?", (saved_id,)).rowcount > 0

    def add_search(self, search_id: str, request: dict, summary: dict, jobs: list[dict]) -> None:
        with closing(self._open()) as db, db:
            db.execute("INSERT INTO searches VALUES (?, ?, ?, ?, ?)",
                       (search_id, json.dumps(request), _now(), json.dumps(summary), json.dumps(jobs)))
            db.execute("DELETE FROM searches WHERE rowid NOT IN "
                       "(SELECT rowid FROM searches ORDER BY rowid DESC LIMIT ?)", (KEEP_SEARCHES,))

    def recent(self) -> list[dict]:
        with closing(self._open()) as db:
            rows = db.execute("SELECT id, request, finished_at, summary FROM searches ORDER BY rowid DESC").fetchall()
        return [{"id": r["id"], "request": json.loads(r["request"]), "finished_at": r["finished_at"],
                 **json.loads(r["summary"])} for r in rows]

    def search(self, search_id: str) -> dict | None:
        with closing(self._open()) as db:
            r = db.execute("SELECT * FROM searches WHERE id = ?", (search_id,)).fetchone()
        if not r:
            return None
        # The degree is read from the description each time, so searches from before this was added have it too.
        jobs = [j | dict(zip(("degree", "degree_quote"), degree_needed(j["description"]))) for j in json.loads(r["jobs"])]
        return {"id": r["id"], "request": json.loads(r["request"]), "finished_at": r["finished_at"],
                **json.loads(r["summary"]), "jobs": self._mark(jobs)}

    # ---------- jobs applied to ----------

    def applications(self) -> list[dict]:
        with closing(self._open()) as db:
            rows = db.execute("SELECT * FROM applications ORDER BY applied_on DESC, rowid DESC").fetchall()
        return [{k: r[k] for k in r.keys() if k not in ("opening", "batch")} for r in rows]

    def add_application(self, job: dict) -> None:
        """Record today as the day this person applied. Does nothing if the job is already recorded."""
        if self._mark([job])[0]["application"]:
            return
        with closing(self._open()) as db, db:
            db.execute("INSERT INTO applications VALUES (?, ?, ?, ?, ?, ?, ?, ?, '', NULL)",
                       (job["id"], opening_of(job), job["title"], job["company"], job["location"], job["link"],
                        job["source"], date.today().isoformat()))

    def set_notes(self, application_id: str, notes: str) -> bool:
        with closing(self._open()) as db, db:
            return db.execute("UPDATE applications SET notes = ? WHERE id = ?", (notes, application_id)).rowcount > 0

    def delete_application(self, application_id: str) -> None:
        with closing(self._open()) as db, db:
            db.execute("DELETE FROM applications WHERE id = ?", (application_id,))
            db.execute("DELETE FROM same_job WHERE application_id = ?", (application_id,))

    def import_applications(self, jobs: list[dict]) -> dict:
        """Add jobs read from a file, leaving out ones already listed. Says how many listings they matched."""
        batch, new = uuid.uuid4().hex[:12], []
        have = self.applications()
        by_company: dict[str, list[dict]] = {}
        for a in have:
            by_company.setdefault(norm_company(a["company"]), []).append(a)
        for job in jobs:
            near = by_company.setdefault(norm_company(job["company"]), [])
            if not already_listed(job, near):
                near.append(job)
                new.append(job)
        with closing(self._open()) as db, db:
            # Listed last to first, so jobs from the same day keep the file's order.
            db.executemany("INSERT INTO applications VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                           [(uuid.uuid4().hex[:12], opening_of(j), j["title"], j["company"], j["location"], j["link"], j["source"],
                             j["applied_on"], j["notes"], batch) for j in reversed(new)])
            ids = {r["id"] for r in db.execute("SELECT id FROM applications WHERE batch = ?", (batch,))}
            searches = [json.loads(r["jobs"]) for r in db.execute("SELECT jobs FROM searches")]
        listings = {j["id"]: j for jobs in searches for j in jobs}
        marked = self._mark(list(listings.values()))
        return {"batch": batch if new else None, "added": len(new), "already": len(jobs) - len(new),
                "matched": sum(bool(j["application"]) and j["application"]["id"] in ids for j in marked),
                "maybe": sum(bool(j["maybe"]) and j["maybe"]["id"] in ids for j in marked)}

    def undo_import(self, batch: str) -> None:
        with closing(self._open()) as db, db:
            db.execute("DELETE FROM same_job WHERE application_id IN (SELECT id FROM applications WHERE batch = ?)", (batch,))
            db.execute("DELETE FROM applications WHERE batch = ?", (batch,))

    def answer_same(self, job: dict, application_id: str, same: bool) -> bool:
        """The person says whether a listing is the job they applied to. It counts for other sites' copies too."""
        with closing(self._open()) as db, db:
            if not db.execute("SELECT 1 FROM applications WHERE id = ?", (application_id,)).fetchone():
                return False
            # The latest answer wins, including one given on another site's copy.
            db.execute("DELETE FROM same_job WHERE application_id = ? AND opening = ?", (application_id, opening_of(job)))
            db.execute("INSERT OR REPLACE INTO same_job VALUES (?, ?, ?, ?)", (application_id, job["id"], opening_of(job), same))
            return True

    # ---------- jobs flagged as not a fit ----------

    def flag(self, job: dict, reason: str) -> None:
        """Keep a job out of these results and later ones. Flagging it again changes the reason."""
        have = self._mark([job])[0]["flag"]
        with closing(self._open()) as db, db:
            db.execute("INSERT INTO flagged VALUES (?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET reason = excluded.reason",
                       (have["id"] if have else job["id"], opening_of(job), reason, date.today().isoformat()))

    def unflag(self, flag_id: str) -> None:
        with closing(self._open()) as db, db:
            db.execute("DELETE FROM flagged WHERE id = ?", (flag_id,))

    def _mark(self, jobs: list[dict]) -> list[dict]:
        """Add each job's application and flag, if any, and an application that might be for it. Another site's copy counts too."""
        with closing(self._open()) as db:
            applications = [dict(r) for r in db.execute("SELECT * FROM applications ORDER BY applied_on DESC, rowid DESC")]
            applied = Finder(applications, [dict(r) for r in db.execute("SELECT * FROM same_job")])
            flagged = _finder(db.execute("SELECT id, opening, reason, flagged_on FROM flagged").fetchall())
        out = []
        for j in jobs:
            application, maybe = applied.look_up(j)
            # A job you applied to always stays in view.
            out.append(j | {"application": application and {k: application[k] for k in ("id", "applied_on", "notes")} | {"imported": bool(application["batch"])},
                            "maybe": maybe and {k: maybe[k] for k in ("id", "title", "company", "location", "applied_on")},
                            "flag": None if application else flagged(j)})
        return out

    # ---------- application profile ----------

    def profile(self) -> dict:
        with closing(self._open()) as db:
            r = db.execute("SELECT data FROM profile").fetchone()
        return json.loads(r["data"]) if r else {}

    def save_profile(self, data: dict) -> None:
        with closing(self._open()) as db, db:
            db.execute("INSERT INTO profile VALUES (1, ?) ON CONFLICT(id) DO UPDATE SET data = excluded.data",
                       (json.dumps(data),))

    def delete_profile(self) -> None:
        """Remove the details and every resume, including the files."""
        if self.resume_dir.is_dir():
            shutil.rmtree(self.resume_dir)
        with closing(self._open()) as db, db:
            db.execute("DELETE FROM profile")
            db.execute("DELETE FROM resumes")

    def resumes(self) -> list[dict]:
        with closing(self._open()) as db:
            rows = db.execute("SELECT * FROM resumes ORDER BY is_default DESC, rowid").fetchall()
        return [{"id": r["id"], "name": r["name"], "size": r["size"], "added_at": r["added_at"],
                 "is_default": bool(r["is_default"]), "path": str(self.resume_dir / r["id"] / r["name"])} for r in rows]

    def add_resume(self, name: str, kind: str, data: bytes) -> str | None:
        """Keep a resume under its own name (employers see it) in a folder of its own. None if there are too many."""
        have = len(self.resumes())
        if have >= MAX_RESUMES:
            return None
        resume_id, name = uuid.uuid4().hex[:12], safe_name(name, kind)
        folder = self.resume_dir / resume_id
        folder.mkdir(parents=True)
        (folder / name).write_bytes(data)
        with closing(self._open()) as db, db:
            db.execute("INSERT INTO resumes VALUES (?, ?, ?, ?, ?)", (resume_id, name, len(data), _now(), have == 0))
        return resume_id

    def set_default_resume(self, resume_id: str) -> None:
        with closing(self._open()) as db, db:
            if db.execute("SELECT 1 FROM resumes WHERE id = ?", (resume_id,)).fetchone():
                db.execute("UPDATE resumes SET is_default = (id = ?)", (resume_id,))

    def delete_resume(self, resume_id: str) -> None:
        found = next((r for r in self.resumes() if r["id"] == resume_id), None)
        if not found:
            return
        shutil.rmtree(Path(found["path"]).parent, ignore_errors=False)
        with closing(self._open()) as db, db:
            db.execute("DELETE FROM resumes WHERE id = ?", (resume_id,))
        if found["is_default"] and (left := self.resumes()):
            self.set_default_resume(left[0]["id"])


def _finder(rows: list[sqlite3.Row]):
    """Looks a job up by its own id, then by its opening."""
    info = [{k: r[k] for k in r.keys() if k != "opening"} for r in rows]
    by_id = {x["id"]: x for x in info}
    by_opening = {r["opening"]: x for r, x in zip(rows, info) if r["opening"]}
    return lambda job: by_id.get(job["id"]) or by_opening.get(opening_of(job))


def safe_name(name: str, kind: str) -> str:
    """A file name that is safe on any computer, with the ending that matches what's inside."""
    stem = re.split(r"[\\/]", name)[-1].rsplit(".", 1)[0]
    stem = re.sub(r"[^\w ()-]+", "", stem).strip()[:80].strip() or "Resume"
    if re.fullmatch(r"(?i)con|prn|aux|nul|com\d|lpt\d", stem):
        stem = f"Resume {stem}"
    return f"{stem}.{kind}"


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")
