"""The web app's server. It only talks to this computer (see app.py)."""
from __future__ import annotations

import json
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from jobhunter.app.export import filename, to_csv, to_xlsx
from jobhunter.app.profile import MAX_RESUME_BYTES, BadResume, Notes, Profile, Remembered, remember, resume_type, suggest
from jobhunter.app.searches import Busy, SearchManager
from jobhunter.app.store import MAX_RESUMES, Store
from jobhunter.search import SearchRequest, search_once

ROOT = Path(__file__).resolve().parents[2]
STATIC = Path(__file__).parent / "static"
LOCAL = ("127.0.0.1", "localhost")
HEADERS = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                               "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
}
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class Flag(BaseModel):
    reason: Literal["not_interested", "not_qualified"]


class ExportRequest(BaseModel):
    format: Literal["xlsx", "csv"]
    ids: list[str] | None = None        # None = every job not flagged, otherwise these, in this order


@lru_cache(maxsize=1)
def _cities() -> list[tuple[str, str]]:
    """(lowercase, as written), biggest cities first."""
    names = json.loads((ROOT / "jobhunter/data/us_cities.json").read_text(encoding="utf-8"))
    return [(n.lower(), n) for n in names]


def find_cities(q: str, limit: int = 8) -> list[str]:
    q = " ".join(q.lower().replace(",", ", ").split())
    q = "st. " + q[6:] if q.startswith("saint ") else "st. " + q[3:] if q.startswith("st ") else q
    return [n for low, n in _cities() if low.startswith(q)][:limit] if len(q) >= 2 else []


def create_app(db_path: str | Path = ROOT / "data/app.db", search=search_once, version: str = "",
               quit_app: Callable[[], None] | None = None) -> FastAPI:
    """quit_app is only given by the downloaded app, which has no window to close."""
    app = FastAPI(title="JobHunter", docs_url=None, redoc_url=None, openapi_url=None)
    store = Store(db_path)
    searches = SearchManager(store, search)
    app.state.searches = searches

    @app.middleware("http")
    async def own_page_only(request: Request, call_next):
        # Other websites, and other programs' pages on this computer, share the browser with this app.
        # Only this app's own page may use the API, because it can return a resume.
        origin, api = request.headers.get("origin"), request.url.path.startswith("/api/")
        elsewhere = request.headers.get("sec-fetch-site") in ("cross-site", "same-site")
        if (origin is not None and origin != f"http://{request.headers.get('host')}") or (api and elsewhere):
            response = JSONResponse({"error": "Requests from other websites aren't allowed."}, status_code=403)
        else:
            response = await call_next(request)
        response.headers.update(HEADERS)
        if api:
            response.headers["Cache-Control"] = "no-store"
        return response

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

    @app.get("/api/about")
    def about() -> dict:
        return {"version": version, "installed": quit_app is not None}

    @app.post("/api/quit")
    def quit_now() -> dict:
        if quit_app is None:
            raise HTTPException(409, "Press Ctrl+C in the window where JobHunter is running.")
        quit_app()
        return {"stopped": True}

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
        jobs = [j for j in found["jobs"] if not j["flag"]]
        if req.ids is not None:
            by_id = {j["id"]: j for j in found["jobs"]}
            jobs = [by_id[i] for i in dict.fromkeys(req.ids) if i in by_id]
        body, kind = (to_xlsx(jobs), XLSX) if req.format == "xlsx" else (to_csv(jobs), "text/csv; charset=utf-8")
        name = filename(found["searched"], found["finished_at"], req.format)
        return Response(body, media_type=kind, headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @app.get("/api/saved")
    def saved() -> list[dict]:
        return store.saved()

    @app.post("/api/saved", status_code=201)
    def save(req: SearchRequest) -> list[dict]:
        store.save(req.model_dump())
        return store.saved()

    @app.delete("/api/saved/{saved_id}")
    def unsave(saved_id: int) -> list[dict]:
        store.delete_saved(saved_id)
        return store.saved()

    @app.get("/api/applications")
    def applications() -> list[dict]:
        return store.applications()

    @app.post("/api/searches/{search_id}/jobs/{job_id}/applied", status_code=201)
    def applied(search_id: str, job_id: str) -> list[dict]:
        store.add_application(find_job(search_id, job_id))
        return store.applications()

    @app.put("/api/applications/{application_id}")
    def set_notes(application_id: str, req: Notes) -> list[dict]:
        if not store.set_notes(application_id, req.notes):
            raise HTTPException(404, "That job is no longer in your applications.")
        return store.applications()

    @app.delete("/api/applications/{application_id}")
    def remove_application(application_id: str) -> list[dict]:
        store.delete_application(application_id)
        return store.applications()

    @app.post("/api/searches/{search_id}/jobs/{job_id}/flag", status_code=204)
    def flag(search_id: str, job_id: str, req: Flag) -> None:
        store.flag(find_job(search_id, job_id), req.reason)

    @app.delete("/api/flagged/{flag_id}", status_code=204)
    def unflag(flag_id: str) -> None:
        store.unflag(flag_id)

    def find_job(search_id: str, job_id: str) -> dict:
        found = store.search(search_id) or _missing()
        return next((j for j in found["jobs"] if j["id"] == job_id), None) or _missing()

    def my_profile(**extra) -> dict:
        return {"profile": Profile(**store.profile()).model_dump(), "resumes": store.resumes(), **extra}

    @app.get("/api/profile")
    def profile() -> dict:
        return my_profile()

    @app.put("/api/profile")
    def save_profile(req: Profile) -> dict:
        store.save_profile(req.model_dump())
        return my_profile()

    @app.post("/api/profile/answers")
    def remember_answers(kept: list[Remembered]) -> dict:
        """Add answers from the browser extension without touching the rest of the profile."""
        try:
            store.save_profile(remember(Profile(**store.profile()), kept).model_dump())
        except ValidationError as e:
            raise HTTPException(422, e.errors()[0]["msg"].removeprefix("Value error, ")) from None
        return my_profile()

    @app.delete("/api/profile")
    def delete_profile() -> dict:
        store.delete_profile()
        return my_profile()

    @app.post("/api/resumes", status_code=201)
    async def add_resume(request: Request, name: str = "Resume") -> dict:
        data = bytearray()
        async for chunk in request.stream():
            data += chunk
            if len(data) > MAX_RESUME_BYTES:
                break       # resume_type explains the limit
        return await run_in_threadpool(_keep_resume, name, bytes(data))

    def _keep_resume(name: str, data: bytes) -> dict:
        try:
            kind = resume_type(data)
        except BadResume as e:
            raise HTTPException(422, str(e)) from None
        if store.add_resume(name, kind, data) is None:
            raise HTTPException(409, f"You can keep {MAX_RESUMES} resumes. Remove one first.")
        found, readable = suggest(data, kind)
        return my_profile(suggested=found, readable=readable)

    @app.post("/api/resumes/{resume_id}/read")
    def read_again(resume_id: str) -> dict:
        """Look for details in a resume that's already here."""
        found = next((r for r in store.resumes() if r["id"] == resume_id), None)
        if not found or not Path(found["path"]).is_file():
            raise HTTPException(404, "That resume is no longer here. Upload it again.")
        data = Path(found["path"]).read_bytes()
        details, readable = suggest(data, resume_type(data))
        return my_profile(suggested=details, readable=readable)

    @app.get("/api/resumes/{resume_id}")
    def get_resume(resume_id: str) -> Response:
        found = next((r for r in store.resumes() if r["id"] == resume_id), None)
        if not found or not Path(found["path"]).is_file():
            raise HTTPException(404, "That resume is no longer here. Upload it again.")
        return FileResponse(found["path"], filename=found["name"], media_type="application/octet-stream")

    @app.post("/api/resumes/{resume_id}/default")
    def default_resume(resume_id: str) -> dict:
        store.set_default_resume(resume_id)
        return my_profile()

    @app.delete("/api/resumes/{resume_id}")
    def delete_resume(resume_id: str) -> dict:
        store.delete_resume(resume_id)
        return my_profile()

    if STATIC.is_dir():
        app.mount("/", StaticFiles(directory=STATIC, html=True))
    return app


def _missing():
    raise HTTPException(404, "That search is no longer saved. Run it again.")
