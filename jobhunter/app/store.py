"""Saved searches and recent searches, kept in data/app.db on this computer."""
from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

KEEP_SEARCHES = 20


class Store:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._open()) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS saved ("
                       " id INTEGER PRIMARY KEY, title TEXT UNIQUE COLLATE NOCASE, request TEXT, saved_at TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS searches ("
                       " id TEXT PRIMARY KEY, request TEXT, finished_at TEXT, summary TEXT, jobs TEXT)")

    def _open(self) -> sqlite3.Connection:
        # A connection per call: requests and searches run on different threads.
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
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
        return r and {"id": r["id"], "request": json.loads(r["request"]), "finished_at": r["finished_at"],
                      **json.loads(r["summary"]), "jobs": json.loads(r["jobs"])}


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")
