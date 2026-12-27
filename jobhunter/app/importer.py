"""Reads a list of jobs someone applied to, from a CSV or Excel file of any shape.

Every tracker is laid out differently, so each column is judged on two things: what it's called and what's in it.
A column called "Where" full of "Chicago, IL" is a location, and an "Applied" column can hold dates, ticks or stages.
The person sees every guess before anything is saved, and can pick a different column.
"""
from __future__ import annotations

import csv
import io
import re
import unicodedata
import zipfile
from collections import Counter
from datetime import date, datetime, timedelta
from urllib.parse import urlsplit

from rapidfuzz import fuzz

from jobhunter.app.profile import has_ssn
from jobhunter.matching import _ROLES, _VOCAB, words

MAX_BYTES, MAX_ROWS, MAX_COLUMNS = 10 * 1024 * 1024, 5000, 200
FIELDS = ("title", "company", "location", "link", "applied_on", "status", "notes", "source", "city", "state")


class BadFile(ValueError):
    """The file can't be read, with a reason to show the person."""


# ---------- what columns are called ----------

# (certain names, names that could also mean something else, words that rule it out)
_NAMES: dict[str, tuple[str, str, str]] = {
    "title": ("job title|title|position|position title|job position|role|role title|job role|job name|position name|role name|"
              "position applied for|job applied for|applied position|vacancy|opening|job opening|designation|occupation|posting title|"
              "puesto|cargo|poste|intitule du poste|stelle|position applied to|role applied for|job title role",
              "job|name|posting|listing|opportunity|what",
              "contact recruiter manager company id number url link type site website board description status date source salary location level posted hiring person"),
    "company": ("company|company name|employer|employer name|organization|organisation|org|firm|business|business name|hiring company|"
                "company applied to|agency|corporation|empresa|entreprise|societe|firma|unternehmen|companies|organization name|"
                "company organization|workplace|institution",
                "name|account|client|who|school|hospital",
                "website url link size type industry description rating contact notes email phone location address page job title info research"),
    "location": ("location|job location|office location|work location|city state|city and state|location city|place|address|"
                 "ubicacion|lieu|ort|standort|office|job city|locations|geography|metro|based in",
                 "where|area|region|site location",
                 "source found heard type preference"),
    "city": ("city|town", "", "state job"),
    "state": ("state|province|state province", "", "city status"),
    "link": ("link|url|job link|job url|job posting|job posting link|job posting url|posting link|posting url|listing url|listing link|"
             "application link|application url|apply link|apply url|link to job|link to posting|link to application|web link|hyperlink|"
             "job ad|job listing link|job description link|jd link|enlace|lien|website link",
             "website|site|web|posting|listing|application|web address|webpage|job description|portal",
             "company resume cover letter contact profile portfolio recruiter calendar drive"),
    "applied_on": ("date applied|applied date|application date|date of application|applied on|date submitted|submitted date|"
                   "submission date|submitted on|date sent|applied at|date app submitted|application submitted|day applied|"
                   "when applied|when did i apply|sent on|date app sent|date application submitted|application sent|applied date time",
                   "date|applied|day|when|timestamp|submitted|sent|fecha|datum|created|created at|date added|added|time",
                   "posted posting deadline due follow followup interview response responded reply heard back saved closing closes close "
                   "updated update modified offer reject rejected rejection start collected decision screen call next last contact contacted via "
                   "year hours method"),
    "status": ("status|application status|current status|stage|application stage|progress|outcome|result|applied y n|applied yes no|"
               "have i applied|applied status|state of application|job status|did i apply|estado|statut|decision",
               "applied|submitted|response|phase|step|update|sent|done|complete|completed",
               "date on when posted salary next"),
    "notes": ("notes|note|comments|comment|remarks|my notes|additional notes|details|other notes|misc|additional info|notas|general notes",
              "description|info|other|thoughts|memo", "salary company job interview"),
    "source": ("source|job board|job site|found on|platform|where found|where i found it|found via|applied via|applied through|"
               "how i found it|application source|job source|website applied|applied on site|via|board",
               "site|website|channel|method", "link url date company"),
}
_CERTAIN = {f: {n for n in names[0].split("|")} for f, names in _NAMES.items()}
_WEAK = {f: {n for n in names[1].split("|") if n} for f, names in _NAMES.items()}
_NOT = {f: set(names[2].split()) for f, names in _NAMES.items()}
# Columns whose names are understood, but aren't something the list keeps by itself. They go in the notes.
_OTHER = re.compile(r"\b(salary|pay|wage|compensation|contact|recruiter|email|phone|resume|cv|cover letter|referral|referred|industry|"
                    r"priority|excitement|rating|level|seniority|type|follow ?up|interview|deadline|offer|req|requisition|id|number|"
                    r"benefits|remote|hybrid|skills|requirements|degree|experience|match)\b")
_PRIVATE = re.compile(r"\b(pass ?words?|pass ?codes?|pwd|pw|log ?in|user ?name|user ?id|ssn|social security|pin|birth|dob|gender|"
                      r"race|ethnicity|disability|veteran|questions? and answers?)\b")


def _plain(text: str) -> str:
    """'📅 dateApplied_(UTC)' -> 'date applied utc'."""
    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", text)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text).split())


def _name_score(field: str, header: str) -> float:
    """0 to 1: how sure the name alone makes us."""
    h = _plain(header)
    if not h:
        return 0.0
    if h in _CERTAIN[field]:
        return 1.0
    parts = set(h.split())
    if parts & _NOT[field]:
        return 0.0
    if h in _WEAK[field]:
        return 0.6
    best = 0.0
    for name in _CERTAIN[field]:
        if f" {name} " in f" {h} ":
            best = max(best, 0.85 - 0.05 * (len(parts) - len(name.split())))
        elif len(h) >= 5 and abs(len(h) - len(name)) <= 2 and fuzz.ratio(h, name) >= 84:
            best = max(best, 0.8)       # a typo, such as "Compnay"
    if not best and parts & _WEAK[field]:
        best = 0.4
    return max(best, 0.0)


# ---------- what's in a cell ----------

_URL = re.compile(r"https?://[^\s<>\"')\]]+|\bwww\.[^\s<>\"')\]]+", re.I)
_BARE_URL = re.compile(r"^[a-z0-9-]+(\.[a-z0-9-]+)+(/\S*)?$", re.I)
_HYPERLINK = re.compile(r'^=HYPERLINK\(\s*"([^"]*)"\s*(?:[,;]\s*"((?:[^"]|"")*)"\s*)?\)$', re.I)
_MARKDOWN = re.compile(r"^\[([^\]]*)\]\((https?://[^)\s]+)\)$")
_NOTION = re.compile(r"\s*\(https?://(?:www\.)?notion\.so/[^)]*\)")
_PLACE = re.compile(r"^[A-Za-z .'\-]+,\s*([A-Z]{2}|[A-Z][a-z]+(?: [A-Z][a-z]+)?)\b(?:[\s,]+\d{5})?|\b(remote|hybrid|on-?site|work from home|wfh|anywhere)\b", re.I)
_YES = {"yes", "y", "true", "1", "x", "✓", "✔", "✔️", "☑", "☑️", "✅", "done", "applied", "submitted", "sent", "complete", "completed", "si", "oui", "ja"}
_NO = {"no", "n", "false", "0", "☐", "✗", "✘", "❌", "✖", "-", "non", "nein", "maybe"}
_NOT_APPLIED = re.compile(r"^(not (yet )?(applied|submitted|started|sent)|not yet|to[ -]?(do|apply|submit)|need(s)? to apply|will apply|plan(ning)? to apply|ready to apply|"
                          r"haven'?t applied|did(n'?t| not) apply|unapplied|saved?|wish ?list(ed)?|book ?marked|interested|not interested|considering|draft|"
                          r"skip(ped)?|researching|preparing|drafting|expired before applying)\b", re.I)
_STAGE = re.compile(r"\b(applied|submitted|reject\w*|declin\w*|interview\w*|screen\w*|offer\w*|pending|waiting|awaiting|ghost\w*|no response|no reply|"
                    r"under review|in review|reviewing|in progress|accepted|withdr[ae]wn?|closed|assessment|phone|final round|hired|denied|"
                    r"unsuccessful|heard back|received|active|archived|not selected)\b", re.I)
_SUFFIX = re.compile(r"\b(inc|llc|ltd|corp|co|company|group|technologies|solutions|systems|partners|bank|university|labs|health|services|holdings|associates)\b\.?$", re.I)


def _link_in(cell: str) -> tuple[str, str]:
    """(the words, the address) in a cell. Either can be empty."""
    cell = cell.strip()
    if m := _HYPERLINK.match(cell):
        return (m[2] or "").replace('""', '"').strip(), m[1].strip()
    if m := _MARKDOWN.match(cell):
        return m[1].strip(), m[2]
    if m := _URL.search(cell):
        url = m[0].rstrip(".,;")
        return re.sub(r"\(\s*\)|\[\s*\]|<\s*>", "", cell.replace(m[0], "")).strip(" -|:,"), url if url.lower().startswith("http") else f"https://{url}"
    if "/" in cell and _BARE_URL.match(cell):       # "linkedin.com/jobs/view/123"
        return "", f"https://{cell}"
    return cell, ""


def _tidy(cell) -> str:
    text = str(cell or "").replace("\x00", "").replace("\u00a0", " ").replace("\u200b", "").strip()
    if re.match(r"'\s*[=+\-@]", text):      # added so spreadsheets don't run it as a formula
        text = text[1:]
    return _NOTION.sub("", text)


def _role_like(text: str) -> bool:
    return 0 < len(text) <= 120 and any(w in _ROLES or w in _VOCAB for w in words(text)) or bool(
        re.search(r"(?i)\b(intern(ship)?|lead|head of|vp|chief|c[etf]o|staff|fellow|apprentice|nurse|teacher|driver|manager)\b", text))


# ---------- dates ----------

_MONTHS = {m: i for i, names in enumerate(("jan january ene enero", "feb february febrero", "mar march marzo", "apr april abr abril", "may mayo",
                                           "jun june junio", "jul july julio", "aug august ago agosto", "sep sept september septiembre",
                                           "oct october octubre", "nov november noviembre", "dec december dic diciembre"), 1) for m in names.split()}
_NUMBERS = re.compile(r"^(?:[a-z]{3,9},?\s+)?(\d{1,4})[/.\-](\d{1,2})(?:[/.\-](\d{2,4}))?(?=$|[\sT,])", re.I)
_MONTH_FIRST = re.compile(r"\b([a-z]{3,10})\.?[\s\-]+(\d{1,2})(?:st|nd|rd|th)?(?:[\s,\-]+(\d{4}|'?\d{2}(?!:)))?\b", re.I)
_DAY_FIRST = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?[\s\-]+(?:de\s+)?([a-z]{3,10})\.?(?:[\s,\-]+(?:de\s+)?(\d{4}|'?\d{2}(?!:)))?\b", re.I)


def read_date(text: str, day_first: bool = False, today: date | None = None) -> date | None:
    """A date in nearly any style. Without a year, it's the most recent one that isn't in the future."""
    today, text = today or date.today(), text.strip()
    if not text or len(text) > 60:
        return None
    if re.fullmatch(r"\d{8}", text):
        return _date(int(text[:4]), int(text[4:6]), int(text[6:]))
    if re.fullmatch(r"\d{5}(\.\d+)?", text) and 40000 <= float(text) <= 60000:      # how spreadsheets store dates
        return date(1899, 12, 30) + timedelta(days=int(float(text)))
    if m := _NUMBERS.match(text):
        a, b, c = int(m[1]), int(m[2]), m[3]
        if len(m[1]) == 4:
            return _date(a, b, int(c)) if c else None
        if len(m[1]) == 3:
            return None
        if c is None and "." in m[0]:
            return None         # "3.5" is a number
        month, day = (b, a) if (day_first and b <= 12) or a > 12 else (a, b)
        return _with_year(c, month, day, today)
    named = [(m.start(), m[3], month, int(m[3 - at])) for pattern, at in ((_MONTH_FIRST, 1), (_DAY_FIRST, 2))
             for m in pattern.finditer(text) if (month := _MONTHS.get(_plain(m[at])))]
    if named:
        _, year, month, day = min(named, key=lambda n: n[0])        # the first, so "3-Dec-26" isn't December 26
        return _with_year(year, month, day, today)
    words_ago = re.fullmatch(r"(?i)(?:about )?(\d+|a|an|one) (day|week|month)s? ago", text)
    if words_ago:
        n = int(words_ago[1]) if words_ago[1].isdigit() else 1
        return today - timedelta(days=n * {"day": 1, "week": 7, "month": 30}[words_ago[2].lower()])
    return today if text.lower() == "today" else today - timedelta(days=1) if text.lower() == "yesterday" else None


def _date(y: int, m: int, d: int) -> date | None:
    try:
        return date(y, m, d) if 1990 <= y <= 2100 else None
    except ValueError:
        return None


def _with_year(year: str | None, month: int, day: int, today: date) -> date | None:
    if year:
        y = int(year.lstrip("'"))
        return _date(y + 2000 if y < 100 else y, month, day)
    this = _date(today.year, month, day)
    return this if this and this <= today else _date(today.year - 1, month, day)


def _day_first(cells: list[str]) -> bool:
    """'13/02/2026' somewhere in the column means the day comes first in all of it. Otherwise it's the US order."""
    pairs = [(int(m[1]), int(m[2])) for c in cells if (m := _NUMBERS.match(c)) and len(m[1]) <= 2]
    return sum(a > 12 for a, _ in pairs) > sum(b > 12 for _, b in pairs)


# ---------- the table ----------

def read_table(data: bytes) -> list[list[str]]:
    if not data.strip():
        raise BadFile("That file is empty.")
    if data[:4] == b"PK\x03\x04":
        return _read_excel(data)
    if data[:4] == b"\xd0\xcf\x11\xe0":
        raise BadFile("That's an older kind of Excel file. Open it, save it as CSV or .xlsx, then try again.")
    if data[:5] == b"%PDF-" or (b"\x00" in data[:1000] and data[:2] not in (b"\xff\xfe", b"\xfe\xff")):
        raise BadFile("That isn't a CSV or Excel file.")
    return _read_csv(_decode(data))


def _decode(data: bytes) -> str:
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def _read_csv(text: str) -> list[list[str]]:
    first, _, rest = text.partition("\n")
    if m := re.fullmatch(r"\"?sep=(.)\"?\s*", first, re.I):       # Excel writes this at the top of some files
        return _split(rest, m[1])
    best, best_score = [], -1.0
    for mark in ",;\t|":
        rows = _split(text, mark)
        widths = Counter(len(r) for r in rows[:200] if any(c.strip() for c in r))
        if not widths:
            continue
        width, count = max(widths.items(), key=lambda w: (w[1] * (w[0] > 1), w[0]))
        score = (count / sum(widths.values())) * (min(width, 6) if width > 1 else 0.1)
        if score > best_score:
            best, best_score = rows, score
    return best


def _split(text: str, mark: str) -> list[list[str]]:
    csv.field_size_limit(MAX_BYTES)
    try:
        return [r[:MAX_COLUMNS] for r in csv.reader(io.StringIO(text, newline=""), delimiter=mark, skipinitialspace=True)]
    except csv.Error:
        return [line.split(mark)[:MAX_COLUMNS] for line in text.splitlines()]


def _read_excel(data: bytes) -> list[list[str]]:
    from openpyxl import load_workbook
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if sum(f.file_size for f in z.infolist()) > 200 * 1024 * 1024:
                raise BadFile("That file is too big to read. Save the sheet with your applications as a CSV.")
        book = load_workbook(io.BytesIO(data), data_only=True)
    except BadFile:
        raise
    except Exception:
        raise BadFile("That Excel file couldn't be opened. Save it as a CSV, then try again.") from None
    sheets = []
    for ws in book.worksheets:
        rows = []
        for row in ws.iter_rows(max_row=min(ws.max_row, MAX_ROWS + 50), max_col=min(ws.max_column, MAX_COLUMNS)):
            rows.append([_excel_text(c) for c in row])
        if any(any(r) for r in rows):
            sheets.append(rows)
    if not sheets:
        raise BadFile("That file is empty.")
    # The sheet that looks most like a list of applications, then the longest.
    return max(sheets, key=lambda rows: (min(_header_row(rows)[1], 3), len(rows)))


def _excel_text(cell) -> str:
    v = cell.value
    text = "" if v is None else v.date().isoformat() if isinstance(v, datetime) else v.isoformat() if isinstance(v, date) else \
        str(int(v)) if isinstance(v, float) and v.is_integer() else str(v)
    target = cell.hyperlink.target if cell.hyperlink else None
    return f'=HYPERLINK("{target}","{text.replace(chr(34), chr(34) * 2)}")' if target and not _URL.search(text) else text


def _known(header: str) -> float:
    return max(_name_score(f, header) for f in _NAMES)


def _header_row(rows: list[list[str]]) -> tuple[int, float]:
    """(which row holds the column names or -1, how many of them we know). Titles and blank lines can come first."""
    best, best_score = -1, 0.0
    for i, row in enumerate(rows[:25]):
        cells = [c.strip() for c in row if c.strip()]
        if any(_URL.search(c) or read_date(c) or len(c) > 80 for c in cells):
            continue
        scores = [_known(c) for c in cells]
        score = sum(s for s in scores if s >= 0.6)
        if score > best_score and (sum(s >= 0.6 for s in scores) >= 2 or (max(scores) == 1 and len(cells) <= 2)):
            best, best_score = i, score
    return best, best_score


class _Column:
    """What fraction of a column's filled cells look like each kind of thing."""

    def __init__(self, index: int, name: str, cells: list[str]) -> None:
        self.index, self.name = index, name
        self.cells = [c for c in cells if c][:300]
        n = len(self.cells) or 1
        text = [_link_in(c) for c in self.cells]
        self.link = sum(bool(u) for _, u in text) / n
        shown = [t for t, _ in text if t]
        share = lambda test: sum(bool(test(t)) for t in shown) / n        # noqa: E731
        self.day_first = _day_first(self.cells)
        self.date = share(lambda t: read_date(t, self.day_first))
        self.yes_no = share(lambda t: t.lower() in _YES | _NO)
        self.stage = share(lambda t: len(t) <= 40 and (t.lower() in _YES | _NO or _STAGE.search(t) or _NOT_APPLIED.match(t)))
        self.place = share(lambda t: len(t) <= 80 and _PLACE.search(t))
        self.role = share(_role_like)
        self.number = share(lambda t: re.fullmatch(r"[$€£]?[\d,.\s%kK\-–]+(/\w+)?", t))
        self.email = share(lambda t: "@" in t and " " not in t)
        self.suffix = share(lambda t: _SUFFIX.search(t))
        self.length = sum(map(len, shown)) / (len(shown) or 1)
        self.variety = len({c.lower() for c in self.cells}) / n
        self.filled = bool(self.cells)

    def fits(self, field: str) -> float:
        """-1 to 1: how well what's in the column suits this field. 0 means it doesn't say."""
        odd = max(self.date, self.number, self.email, self.yes_no)
        words_only = 0 if self.link > 0.5 and self.length > 0 else self.link
        if field == "title":
            return -1 if max(odd, words_only) > 0.5 else -0.4 if self.place > 0.6 or self.length > 120 else self.role
        if field == "company":
            if max(odd, words_only) > 0.5 or self.length > 80:
                return -1
            return -0.4 if self.role > 0.6 or self.place > 0.6 or (self.stage > 0.6 and self.variety < 0.5) else 0.15 + self.suffix / 2
        if field in ("location", "city", "state"):
            return -1 if max(odd, self.link) > 0.5 or self.length > 120 else self.place if field == "location" else 0
        if field == "link":
            return self.link if self.link >= 0.3 else -1
        if field == "applied_on":
            return self.date if self.date >= 0.3 else -1
        if field == "status":
            return -1 if max(self.date, self.link) > 0.5 or self.length > 60 else self.stage if self.stage > 0.4 else -0.3
        if field == "notes":
            return -1 if max(self.date, self.link, self.yes_no) > 0.8 else 0.2 if self.length > 40 else 0
        return -1 if max(self.date, self.number) > 0.5 else 0      # source


def _choose(columns: list[_Column], named: bool) -> dict[str, int]:
    """Give each field the column that suits it best, surest first."""
    scores = []
    for c in columns:
        if not c.filled or _PRIVATE.search(_plain(c.name)):
            continue
        for f in FIELDS:
            name, fit = _name_score(f, c.name) if named else 0.0, c.fits(f)
            if fit <= -1 or (f in ("notes", "source", "city", "state") and name < 0.4):
                continue
            total = name + 0.8 * fit
            if not name and _OTHER.search(_plain(c.name)):
                total -= 0.5        # "Follow up" holds dates too, but not this one
            elif not name and named and f in ("applied_on", "link") and _plain(c.name) and set(_plain(c.name).split()) & _NOT[f]:
                total -= 0.5
            scores.append((total, -c.index, f, c.index))
    chosen: dict[str, int] = {}
    for total, _, f, i in sorted(scores, reverse=True):
        if total >= 0.5 and f not in chosen and i not in chosen.values():
            chosen[f] = i
    # Still no job or company? Take the likeliest plain-text column that isn't spoken for.
    for f in ("title", "company"):
        if f not in chosen:
            left = [c for c in columns if c.filled and c.index not in chosen.values() and c.fits(f) > 0 and c.length <= 80 and c.variety > 0.3
                    and not (_OTHER.search(_plain(c.name)) or _PRIVATE.search(_plain(c.name)))]
            if left:
                near = chosen.get("title", chosen.get("company", 0))
                chosen[f] = max(left, key=lambda c: (round(c.fits(f), 1), -abs(c.index - near))).index
    if "location" in chosen and chosen.get("city") is None:
        chosen.pop("state", None)
    return chosen


# ---------- the jobs ----------

_BOARDS = {"linkedin": "LinkedIn", "indeed": "Indeed", "glassdoor": "Glassdoor", "ziprecruiter": "ZipRecruiter", "monster": "Monster", "dice": "Dice",
           "joinhandshake": "Handshake", "wellfound": "Wellfound", "builtin": "Built In", "simplyhired": "SimplyHired"}
_SLUG = re.compile(r"^(?:[\w-]+\.)?(?:greenhouse\.io|lever\.co|ashbyhq\.com|workable\.com|smartrecruiters\.com)/(?:embed/)?([\w%.-]+)", re.I)


def _company_from(link: str) -> str:
    """Employers' own forms have the company in the address: jobs.lever.co/acme-labs/... is Acme Labs."""
    u = urlsplit(link)
    host = u.netloc.lower().removeprefix("www.")
    if (m := _SLUG.match(host + u.path)) and m[1].lower() not in ("jobs", "j", "job_app", "job_board", "embed"):
        slug = m[1]
    elif m := re.match(r"([\w-]+)\.(?:wd\d+\.myworkdayjobs\.com|applytojob\.com|bamboohr\.com|icims\.com)$", host):
        slug = re.sub(r"^(careers|jobs)-", "", m[1])
    else:
        return ""
    return re.sub(r"[-_%.]+|(?<=[a-z])(?=[A-Z])", " ", slug).strip().title()


def _title_and_company(text: str) -> tuple[str, str]:
    """'Data Analyst at Acme' or 'Acme - Data Analyst', when one column holds both."""
    if m := re.fullmatch(r"(.+?)\s+(?:at|@)\s+(.+)", text, re.I):
        return m[1].strip(), m[2].strip()
    parts = re.split(r"\s+[-–—|]\s+|\s*\|\s*", text)
    if len(parts) == 2:
        first, second = map(_role_like, parts)
        if first != second:
            return (parts[0], parts[1]) if first else (parts[1], parts[0])
    return text, ""


def read_jobs(data: bytes, columns: dict[str, int | None] | None = None, today: date | None = None) -> dict:
    """The jobs in a file, with how it was read. columns holds the person's own choices, which win over the guesses."""
    today = today or date.today()
    table = [[_tidy(c) for c in row] for row in read_table(data)]
    table = [r for r in table if any(r)]
    if not table:
        raise BadFile("That file is empty.")
    width = max(map(len, table))
    table = [r + [""] * (width - len(r)) for r in table]
    at, score = _header_row(table)
    # Some people list one job per column, with the names down the side.
    side = sum(s for r in table if (s := _known(r[0])) >= 0.6)
    if width > 1 and score < 2 and side >= 3 and side > score:
        table = [list(r) for r in zip(*table)]
        width = len(table[0])
        at, score = _header_row(table)
    if at < 0 and len(table) > 1 and _odd_one_out(table):
        at = 0
    named = at >= 0
    names = [n or f"Column {i + 1}" for i, n in enumerate(table[at])] if named else [f"Column {i + 1}" for i in range(width)]
    rows = table[at + 1:] if named else table
    rows = [r for r in rows if not (named and r == table[at])]
    too_many = len(rows) > MAX_ROWS
    rows = rows[:MAX_ROWS]
    cols = [_Column(i, names[i], [r[i] for r in rows]) for i in range(width)]
    chosen = _choose(cols, named)
    for field, i in (columns or {}).items():
        if field not in FIELDS or (i is not None and not 0 <= i < width):
            continue
        chosen = {f: x for f, x in chosen.items() if f != field and x != i}
        if i is not None:
            chosen[field] = i

    ours = {"match %", "why this level", "searched for"} <= {n.lower() for n in names}      # made by JobHunter, so the rest is about the listing
    private = [c for c in cols if c.filled and _PRIVATE.search(_plain(c.name))]
    dropped = columns is not None and "notes" in columns and columns["notes"] is None      # they don't want notes
    extra = [] if ours or dropped or not named else [c for c in cols if c.filled and c.index not in chosen.values() and c not in private and c.name != f"Column {c.index + 1}"]
    jobs = [j for r in rows if (j := _job(r, chosen, cols, extra, {c.index for c in private}, today))]
    return {
        "columns": [{"index": c.index, "name": c.name, "example": next((_link_in(x)[0] or x for x in c.cells), "")[:60]} for c in cols if c.filled],
        "chosen": {f: chosen.get(f) for f in FIELDS}, "jobs": jobs, "unread": len(rows) - len(jobs),
        "private": [c.name for c in private], "too_many": too_many,
    }


def _odd_one_out(table: list[list[str]]) -> bool:
    """True if the first row can't be a job, because it lacks the dates or links every other row has."""
    first, rest = table[0], table[1:]
    typed = [i for i in range(len(first)) if sum(bool(_link_in(r[i])[1] or read_date(r[i])) for r in rest) > len(rest) / 2]
    return bool(typed) and all(first[i] and not (_link_in(first[i])[1] or read_date(first[i])) for i in typed)


def _job(row: list[str], chosen: dict[str, int], cols: list[_Column], extra: list[_Column], private: set[int], today: date) -> dict | None:
    def cell(field: str) -> str:
        return row[chosen[field]] if field in chosen else ""

    def words_in(field: str) -> str:
        return " ".join(_link_in(cell(field))[0].split())

    title, company = words_in("title"), words_in("company")
    link = _link_in(cell("link"))[1]
    if not link:        # it may be behind the job's name, or in a column of its own that wasn't picked
        spare = [c for i, c in enumerate(row) if i not in private and i != chosen.get("company") and "website" not in _plain(cols[i].name)]
        link = next((u for c in [cell("title"), *spare] if (u := _link_in(c)[1]) and re.search(r"job|career|apply|greenhouse|lever|ashby|workday|gh_jid", u, re.I)), "")
    if title and not company:
        title, company = _title_and_company(title)
    company = company or _company_from(link)
    if not title and not company:
        return None
    if sum(map(bool, row)) == 1 and "title" in chosen and "company" in chosen:
        return None         # a heading between jobs, such as "October"
    place = words_in("location") or ", ".join(filter(None, (words_in("city"), words_in("state"))))
    when = read_date(words_in("applied_on"), cols[chosen["applied_on"]].day_first, today) if "applied_on" in chosen else None
    if when and when > today:
        when = None
    status = words_in("status")
    said = status.lower()
    ticks = "status" in chosen and cols[chosen["status"]].yes_no > 0.8
    sent = not (said in _NO or _NOT_APPLIED.match(status) or (not status and ticks and not when))
    if status and not when and (d := read_date(status, today=today)) and d <= today:
        when, sent, status = d, True, ""        # some rows have the date where others have "Yes"

    notes = [cell("notes")] if cell("notes") else []
    if status and said not in _YES | _NO:
        notes.append(f"Status: {status}")
    notes += [f"{c.name}: {row[c.index]}" for c in extra if row[c.index] and len(row[c.index]) <= 300 and row[c.index] != link]
    host = urlsplit(link).netloc.lower()
    return {
        "title": title[:300], "company": company[:200], "location": place[:200], "link": link[:2000] if link.lower().startswith(("http://", "https://")) else "",
        "applied_on": when.isoformat() if when else "", "notes": "\n".join(n for n in notes if not has_ssn(n))[:10_000],
        "source": (words_in("source") or next((name for key, name in _BOARDS.items() if key in host), ""))[:80],
        "sent": bool(sent),
    }
