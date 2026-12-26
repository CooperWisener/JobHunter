"""The web app's server. It only talks to this computer (see app.py)."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware

from jobhunter.app.export import filename, to_csv, to_xlsx
from jobhunter.app.searches import Busy, SearchManager
from jobhunter.app.store import Store
from jobhunter.search import SearchRequest, search_once

ROOT = Path(__file__).resolve().parents[2]
STATIC = Path(__file__).parent / "static"
LOCAL = ("127.0.0.1", "localhost")
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class ExportRequest(BaseModel):
    format: Literal["xlsx", "csv"]
    ids: list[str] | None = None        # None = every job, otherwise these, in this order


@lru_cache(maxsize=1)
def _cities() -> list[tuple[str, str]]:
    """(lowercase, as written), biggest cities first."""
    names = json.loads((ROOT / "jobhunter/data/us_cities.json").read_text(encoding="utf-8"))
    return [(n.lower(), n) for n in names]


def find_cities(q: str, limit: int = 8) -> list[str]:
    q = " ".join(q.lower().replace(",", ", ").split())
    q = "st. " + q[6:] if q.startswith("saint ") else "st. " + q[3:] if q.startswith("st ") else q
    return [n for low, n in _cities() if low.startswith(q)][:limit] if len(q) >= 2 else []


def create_app(db_path: str | Path = ROOT / "data/app.db", search=search_once) -> FastAPI:
    app = FastAPI(title="JobHunter", docs_url=None, redoc_url=None, openapi_url=None)
    store = Store(db_path)
    searches = SearchManager(store, search)
    app.state.searches = searches

    @app.middleware("http")
    async def same_computer_only(request: Request, call_next):
        # Another website open in the same browser could send requests here. Refuse them.
        origin = request.headers.get("origin")
        if origin is not None and urlsplit(origin).hostname not in LOCAL:
            return JSONResponse({"error": "Requests from other websites aren't allowed."}, status_code=403)
        return await call_next(request)

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(LOCAL))

    @app.exception_handler(RequestValidationError)
    async def bad_input(_, exc: RequestValidationError):
        first = exc.errors()[0]
        name = next((str(p) for p in reversed(first["loc"]) if isinstance(p, str) and p != "body"), "")
        msg = first["msg"].removeprefix("Value error, ")
        plain = first["type"] == "value_error"      # written by us, so it already reads well
        return JSONResponse({"error": msg if plain else f"{name.replace('_', ' ')}: {msg}", "field": name}, status_code=422)

    @app.exception_handler(HTTPException)
    async def http_error(_, exc: HTTPException):
        return JSONResponse({"error": exc.detail}, status_code=exc.status_code)

    @app.get("/api/cities")
    def cities(q: str = "") -> list[str]:
        return find_cities(q[:80])

    @app.get("/api/searches")
    def recent() -> dict:
        return {"running": searches.running_id(), "recent": store.recent()}

    @app.post("/api/searches", status_code=201)
    def start(req: SearchRequest) -> dict:
        try:
            return {"id": searches.start(req)}
        except Busy:
            raise HTTPException(409, "A search is already running. Wait for it to finish, or cancel it.") from None

    @app.get("/api/searches/{search_id}")
    def status(search_id: str) -> dict:
        return searches.get(search_id) or _missing()

    @app.post("/api/searches/{search_id}/cancel")
    def cancel(search_id: str) -> dict:
        return {"cancelled": searches.stop(search_id)}

    @app.post("/api/searches/{search_id}/export")
    def export(search_id: str, req: ExportRequest) -> Response:
        found = store.search(search_id) or _missing()
        jobs = found["jobs"]
        if req.ids is not None:
            by_id = {j["id"]: j for j in jobs}
            jobs = [by_id[i] for i in dict.fromkeys(req.ids) if i in by_id]
        body, kind = (to_xlsx(jobs), XLSX) if req.format == "xlsx" else (to_csv(jobs), "text/csv; charset=utf-8")
        name = filename(found["request"]["title"], found["finished_at"], req.format)
        return Response(body, media_type=kind, headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @app.get("/api/saved")
    def saved() -> list[dict]:
        return store.saved()

    @app.post("/api/saved", status_code=201)
    def save(req: SearchRequest) -> list[dict]:
        store.save_title(req.model_dump())
        return store.saved()

    @app.delete("/api/saved/{saved_id}")
    def unsave(saved_id: int) -> list[dict]:
        store.delete_saved(saved_id)
        return store.saved()

    if STATIC.is_dir():
        app.mount("/", StaticFiles(directory=STATIC, html=True))
    return app


def _missing():
    raise HTTPException(404, "That search is no longer saved. Run it again.")
