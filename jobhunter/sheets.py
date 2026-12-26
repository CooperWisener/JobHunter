"""Write jobs to one Google Sheet: a tab per category, plus an Archive tab.

Safety rules, so your Applied column is never disturbed:
  - Existing rows are never rewritten. New rows are only added at the bottom.
  - Sorting and archiving move whole rows, so everything on a row stays together,
    including any extra columns you add to the right.
  - Each tab's changes go in one request, which Google applies fully or not at all.
  - If a tab's header isn't what we expect, that tab is left alone.
"""
from __future__ import annotations

import logging
import os
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

import gspread
from google.auth.exceptions import GoogleAuthError

from jobhunter.models import Job
from jobhunter.salary import salary_text

log = logging.getLogger("sheets")

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
ARCHIVE = "Archive"
# (header, width in pixels)
COLUMNS = [
    ("Job Title", 300), ("Company", 180), ("Location", 140), ("Level", 110),
    ("Experience Needed", 170), ("Why This Level", 210), ("Salary Range", 160),
    ("Market Average", 120), ("Salary Comparison", 135),   # filled in by a later phase
    ("Date Posted", 100), ("Date Collected", 110), ("Source", 90), ("Apply Link", 85),
    ("Applied", 75), ("Job ID", 110),
]
HEADERS = [name for name, _ in COLUMNS]
WIDTH = len(HEADERS)
COL = {name: i for i, name in enumerate(HEADERS)}
ARCHIVE_EXTRA = ["Category", "Archived On"]
_EPOCH = date(1899, 12, 30)   # Google Sheets stores dates as days since this


class SheetError(Exception):
    """A problem the user can fix; the message says how."""


@dataclass
class SyncResult:
    saved: list[Job] = field(default_factory=list)      # now on the sheet (added or already there)
    added: dict[str, int] = field(default_factory=dict)
    archived: dict[str, int] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)


# ---------- connecting ----------

def is_configured() -> bool:
    return bool(os.getenv("GOOGLE_SA_KEY_PATH") or os.getenv("SHEET_ID"))


def connect():
    """Open the sheet named in .env, or raise SheetError saying what to fix."""
    key_path, sheet_id = (os.getenv(k, "").strip() for k in ("GOOGLE_SA_KEY_PATH", "SHEET_ID"))
    if not key_path or not sheet_id:
        raise SheetError("Set both GOOGLE_SA_KEY_PATH and SHEET_ID in .env.")
    if not Path(key_path).is_file():
        raise SheetError(f"No key file at {key_path}. Check GOOGLE_SA_KEY_PATH in .env.")
    if m := re.search(r"/d/([\w-]+)", sheet_id):    # the full web address works too
        sheet_id = m.group(1)
    try:
        client = gspread.service_account(filename=key_path, scopes=SCOPES)
    except (ValueError, KeyError) as e:
        raise SheetError(f"{key_path} isn't a service-account key file ({e}).") from e
    try:
        return client.open_by_key(sheet_id)
    except gspread.SpreadsheetNotFound as e:
        raise SheetError("Google can't find that sheet. Check SHEET_ID in .env.") from e
    except PermissionError as e:
        raise SheetError(
            "Google refused access. Share the sheet with the service account's email (client_email in "
            f"the key file) as an Editor, and turn on the Google Sheets API. Details: {e.__cause__}") from e
    except (gspread.exceptions.APIError, GoogleAuthError, OSError) as e:
        raise SheetError(f"Couldn't reach Google Sheets: {e}") from e


# ---------- cells ----------

def _serial(d: date) -> int:
    return (d - _EPOCH).days


def _to_date(v) -> date | None:
    """A date cell comes back as a number, or as text if you typed it."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return _EPOCH + timedelta(days=int(v))
    try:
        return date.fromisoformat(str(v).strip())
    except ValueError:
        return None


def _text(s: str) -> dict:
    # stringValue is always literal, so a title starting with "=" can't run as a formula.
    return {"userEnteredValue": {"stringValue": s}} if s else {}


def _date(d: date | None) -> dict:
    fmt = {"userEnteredFormat": {"numberFormat": {"type": "DATE", "pattern": "yyyy-mm-dd"}}}
    return {"userEnteredValue": {"numberValue": _serial(d)}} | fmt if d else fmt


def _link(url: str) -> dict:
    if not url.lower().startswith(("http://", "https://")):
        return {}
    return {"userEnteredValue": {"formulaValue": '=HYPERLINK("{}","Apply")'.format(url.replace('"', "%22"))}}


def _row(job: Job) -> dict:
    yes_no = {"condition": {"type": "ONE_OF_LIST", "values": [{"userEnteredValue": v} for v in "YN"]},
              "strict": True, "showCustomUi": True}
    cells = {
        "Job Title": _text(job.title), "Company": _text(job.company), "Location": _text(job.location),
        "Level": _text(job.level), "Experience Needed": _text(job.experience_needed),
        "Why This Level": _text(job.level_basis),
        "Salary Range": _text(salary_text(job.min_amount, job.max_amount, job.interval,
                                          job.currency, job.salary_source)),
        "Date Posted": _date(job.date_posted), "Date Collected": _date(job.date_collected or date.today()),
        "Source": _text(job.source), "Apply Link": _link(job.apply_url or job.job_url),
        "Applied": _text("N") | {"dataValidation": yes_no}, "Job ID": _text(job.job_id),
    }
    return {"values": [cells.get(h, {}) for h in HEADERS]}


def _grid(sheet_id: int, r0: int, r1: int | None, c0: int, c1: int | None) -> dict:
    g = {"sheetId": sheet_id, "startRowIndex": r0, "startColumnIndex": c0}
    return g | ({"endRowIndex": r1} if r1 is not None else {}) | ({"endColumnIndex": c1} if c1 is not None else {})


# ---------- the sheet ----------

@dataclass
class _Tab:
    title: str
    sheet_id: int
    rows: int
    cols: int


class JobSheet:
    def __init__(self, spreadsheet) -> None:
        self.ss = spreadsheet

    def _tabs(self) -> dict[str, _Tab]:
        out = {}
        for s in self.ss.fetch_sheet_metadata()["sheets"]:
            p = s["properties"]
            grid = p.get("gridProperties", {})
            out[p["title"]] = _Tab(p["title"], p["sheetId"], grid.get("rowCount", 0), grid.get("columnCount", 0))
        return out

    def _read(self, title: str) -> list[list]:
        name = "'" + title.replace("'", "''") + "'"
        return self.ss.values_get(name, params={"valueRenderOption": "UNFORMATTED_VALUE"}).get("values", [])

    def _ensure_tab(self, title: str, headers: list[str], tabs: dict[str, _Tab]) -> list[list]:
        """Create or set up the tab if needed. Returns its rows, header first."""
        reqs: list[dict] = []
        if title in tabs:
            values = self._read(title)
            if values:
                got = [str(v).strip() for v in values[0][:len(headers)]]
                if got != headers:
                    raise SheetError(f"The header row of '{title}' has changed, so that tab was left alone. "
                                     f"Expected: {', '.join(headers)}")
                return values
            tab = tabs[title]
            if tab.cols < len(headers):
                reqs.append({"appendDimension": {"sheetId": tab.sheet_id, "dimension": "COLUMNS",
                                                 "length": len(headers) - tab.cols}})
                tab.cols = len(headers)
        else:
            tab = _Tab(title, max((t.sheet_id for t in tabs.values()), default=0) + 1, 1000, 26)
            reqs.append({"addSheet": {"properties": {
                "sheetId": tab.sheet_id, "title": title,
                "gridProperties": {"rowCount": tab.rows, "columnCount": tab.cols}}}})
        sid = tab.sheet_id
        bold = {"textFormat": {"bold": True}, "backgroundColorStyle": {"rgbColor": {"red": .9, "green": .92, "blue": .95}}}
        reqs += [
            {"updateSheetProperties": {"properties": {"sheetId": sid, "gridProperties": {"frozenRowCount": 1}},
                                       "fields": "gridProperties.frozenRowCount"}},
            {"updateCells": {"start": {"sheetId": sid, "rowIndex": 0, "columnIndex": 0},
                             "rows": [{"values": [_text(h) | {"userEnteredFormat": bold} for h in headers]}],
                             "fields": "userEnteredValue,userEnteredFormat"}},
        ]
        for i, (name, width) in enumerate(COLUMNS):
            reqs.append({"updateDimensionProperties": {
                "range": {"sheetId": sid, "dimension": "COLUMNS", "startIndex": i, "endIndex": i + 1},
                "properties": {"pixelSize": width, "hiddenByUser": name == "Job ID"},
                "fields": "pixelSize,hiddenByUser"}})
        self.ss.batch_update({"requests": reqs})
        tabs[title] = tab
        return [headers]

    def sync(self, jobs: list[Job], tab_names: list[str], archive_after_days: int | None,
             today: date | None = None) -> SyncResult:
        """Add new jobs, archive old ones and sort, tab by tab. One tab failing doesn't stop the rest."""
        today = today or date.today()
        result = SyncResult()
        by_tab: dict[str, list[Job]] = defaultdict(list)
        for j in jobs:
            by_tab[j.category].append(j)
        tabs = self._tabs()
        archive = self._ensure_tab(ARCHIVE, HEADERS + ARCHIVE_EXTRA, tabs)
        archived_ids = _ids(archive)
        archive_end = len(archive)     # first free row

        for title in dict.fromkeys([*tab_names, *by_tab]):
            try:
                values = self._ensure_tab(title, HEADERS, tabs)
                on_sheet = _ids(values) | archived_ids
                new = [j for j in by_tab[title] if j.job_id not in on_sheet]
                old = _rows_to_archive(values, archive_after_days, today)
                reqs = self._archive_requests(title, values, old, tabs, archive_end, today)
                if new:
                    reqs.append({"appendCells": {"sheetId": tabs[title].sheet_id, "rows": [_row(j) for j in new],
                                                 "fields": "userEnteredValue,userEnteredFormat.numberFormat,dataValidation"}})
                if reqs:
                    # No end row or column: whole rows move, including columns you added.
                    reqs.append({"sortRange": {"range": _grid(tabs[title].sheet_id, 1, None, 0, None), "sortSpecs": [
                        {"dimensionIndex": COL[c], "sortOrder": "DESCENDING"} for c in ("Date Posted", "Date Collected")]}})
                    self.ss.batch_update({"requests": reqs})
                archive_end += len(old)
                self._check_applied(title, values, old, result)
                result.saved += by_tab[title]
                result.added[title], result.archived[title] = len(new), len(old)
                log.info("[%s] added %d, archived %d", title, len(new), len(old))
            except (SheetError, gspread.exceptions.GSpreadException, OSError) as e:
                log.error("[%s] not updated: %s", title, e)
                result.errors.append(f"{title}: {e}")
        return result

    def _archive_requests(self, title: str, values: list[list], old: list[int], tabs: dict[str, _Tab],
                          dest: int, today: date) -> list[dict]:
        if not old:
            return []
        src, arc = tabs[title], tabs[ARCHIVE]
        extra = max(len(r) for r in values) - WIDTH      # columns you added
        first_extra = WIDTH + len(ARCHIVE_EXTRA)
        reqs: list[dict] = []
        for dim, need, have in (("ROWS", dest + len(old), arc.rows), ("COLUMNS", first_extra + extra, arc.cols)):
            if need > have:
                reqs.append({"appendDimension": {"sheetId": arc.sheet_id, "dimension": dim, "length": need - have}})
        for n, r in enumerate(old):
            spans = [(0, WIDTH, 0)] + ([(WIDTH, WIDTH + extra, first_extra)] if extra > 0 else [])
            for c0, c1, to in spans:
                reqs.append({"copyPaste": {
                    "source": _grid(src.sheet_id, r, r + 1, c0, c1),
                    "destination": _grid(arc.sheet_id, dest + n, dest + n + 1, to, to + c1 - c0),
                    "pasteType": "PASTE_NORMAL"}})
        reqs.append({"updateCells": {
            "start": {"sheetId": arc.sheet_id, "rowIndex": dest, "columnIndex": WIDTH},
            "rows": [{"values": [_text(title), _date(today)]} for _ in old],
            "fields": "userEnteredValue,userEnteredFormat.numberFormat"}})
        # Add blank rows first: Google won't delete every unfrozen row on a tab.
        reqs.append({"appendDimension": {"sheetId": src.sheet_id, "dimension": "ROWS", "length": len(old)}})
        for r in reversed(old):      # bottom-up, so earlier row numbers stay right
            reqs.append({"deleteDimension": {"range": {"sheetId": src.sheet_id, "dimension": "ROWS",
                                                       "startIndex": r, "endIndex": r + 1}}})
        arc.rows, arc.cols = max(arc.rows, dest + len(old)), max(arc.cols, first_extra + max(extra, 0))
        return reqs

    def _check_applied(self, title: str, before: list[list], old: list[int], result: SyncResult) -> None:
        """Re-read the tab and confirm every earlier job kept its Applied value."""
        gone = {_cell(before[r], "Job ID") for r in old}
        was = {k: v for k, v in _applied(before).items() if k not in gone}
        if not was:
            return
        now = _applied(self._read(title))
        changed = [k for k, v in was.items() if now.get(k) != v]
        if changed:
            msg = (f"{title}: Applied differs for {len(changed)} job(s) after the update (Job ID {', '.join(changed[:5])}). "
                   "This is expected only if you were editing the tab at that moment.")
            log.error(msg)
            result.errors.append(msg)


def _cell(row: list, name: str):
    return row[COL[name]] if len(row) > COL[name] else ""


def _ids(values: list[list]) -> set[str]:
    return {str(_cell(r, "Job ID")) for r in values[1:]} - {""}


def _applied(values: list[list]) -> dict[str, str]:
    return {str(_cell(r, "Job ID")): str(_cell(r, "Applied")) for r in values[1:] if _cell(r, "Job ID")}


def _rows_to_archive(values: list[list], days: int | None, today: date) -> list[int]:
    """Rows collected more than `days` ago that you haven't applied to."""
    if days is None:
        return []
    out = []
    for i, r in enumerate(values[1:], start=1):
        collected = _to_date(_cell(r, "Date Collected"))
        not_applied = str(_cell(r, "Applied")).strip().upper() in ("", "N")
        if _cell(r, "Job ID") and collected and not_applied and (today - collected).days > days:
            out.append(i)
    return out
