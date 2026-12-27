"""Turn results into an Excel or CSV file. Listing text can never run as a formula in either."""
from __future__ import annotations

import csv
import io
import re
from datetime import date

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

# (header, key in the job row, width in characters)
COLUMNS = [
    ("Match %", "match", 9), ("Job Title", "title", 45), ("Searched For", "searched_title", 24), ("Company", "company", 28), ("Location", "location", 20),
    ("Level", "level", 17), ("Experience Needed", "experience", 24), ("Degree Needed", "degree", 15), ("Why This Level", "level_reason", 34),
    ("Salary Range", "pay", 25), ("Date Posted", "date_posted", 13), ("Date Collected", "date_collected", 14),
    ("Source", "source", 12), ("Apply Link", "link", 11), ("Applied", "application", 9),
]
HEADERS = [c[0] for c in COLUMNS]
_LINK_STYLE = Font(color="0563C1", underline="single")


def to_csv(jobs: list[dict]) -> bytes:
    out = io.StringIO(newline="")
    w = csv.writer(out)
    w.writerow(HEADERS)
    for j in jobs:
        w.writerow([_csv_safe(_value(j, key)) for _, key, _ in COLUMNS])
    return out.getvalue().encode("utf-8-sig")       # -sig so Excel reads accents correctly


def _value(job: dict, key: str):
    if key == "application":
        return "Y" if job.get(key) else "Maybe" if job.get("maybe") else "N"
    return job.get(key) or "Not stated" if key == "degree" else job.get(key)


def _csv_safe(v):
    """Spreadsheets run text starting with these as a formula; a leading ' stops that."""
    if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + v
    return "" if v is None else v


def to_xlsx(jobs: list[dict]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Jobs"
    ws.append(HEADERS)
    for cell in ws[1]:
        cell.font, cell.fill = Font(bold=True), PatternFill("solid", fgColor="E6EBF2")
    for r, job in enumerate(jobs, start=2):
        for c, (_, key, _) in enumerate(COLUMNS, start=1):
            _fill(ws.cell(r, c), key, _value(job, key))
    for i, (_, _, width) in enumerate(COLUMNS, start=1):
        ws.column_dimensions[get_column_letter(i)].width = width
    ws.freeze_panes = "A2"
    last = max(len(jobs) + 1, 2)
    ws.auto_filter.ref = f"A1:{get_column_letter(len(COLUMNS))}{last}"
    yes_no = DataValidation(type="list", formula1='"Y,N,Maybe"', allow_blank=True)
    applied = get_column_letter(HEADERS.index("Applied") + 1)
    yes_no.add(f"{applied}2:{applied}{last}")
    ws.add_data_validation(yes_no)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def _fill(cell, key: str, value) -> None:
    if value in (None, ""):
        return
    if key in ("date_posted", "date_collected"):
        cell.value, cell.number_format = date.fromisoformat(value), "yyyy-mm-dd"
    elif key == "link":
        cell.value, cell.hyperlink, cell.font = "Apply", value, _LINK_STYLE
    elif isinstance(value, str):
        cell.value = ILLEGAL_CHARACTERS_RE.sub("", value)
        cell.data_type = "s"        # plain text, even if it starts with "="
        cell.alignment = Alignment(vertical="top")
    else:
        cell.value = value


def filename(titles: list[str], day: str, ext: str) -> str:
    name = titles[0] + (f" and {len(titles) - 1} more" if len(titles) > 1 else "")
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "jobs"
    return f"{slug}-{day[:10]}.{ext}"
