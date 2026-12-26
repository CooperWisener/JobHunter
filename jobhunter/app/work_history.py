"""Reading past and current jobs from a resume's text, for its owner to check.

Rules only, on this computer. Resumes are laid out in endless ways, so this looks for the one thing nearly every
job has, a range of dates, and reads the lines around it. What isn't clear is left blank.
"""
from __future__ import annotations

import json
import re
from datetime import date
from functools import lru_cache
from pathlib import Path

CITIES = Path(__file__).resolve().parent.parent / "data" / "us_cities.json"
MAX_JOBS = 20

_MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
_NOW = r"present|current(?:ly)?|now|today|ongoing|to date"
_DATE = (r"(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?,?\s+(?:\d{1,2},?\s+)?(?:\d{4}|['\u2019]\d{2})"
         r"|(?:spring|summer|fall|autumn|winter),?\s+\d{4}|\d{1,2}\s?/\s?(?:\d{1,2}\s?/\s?)?(?:\d{4}|\d{2})|(?:19|20)\d{2}(?:[-.]\d{2})?)(?!\d)")
_BARE_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
# "June 2023 - Present", "06/2022 to 08/2022", "June - August 2022", "Since June 2023"
_RANGE = re.compile(rf"\(?\b(?:(?:since|from)\s+(?P<since>{_DATE})(?!\s*(?:[-\u2010-\u2015]|to\b|until\b))"
                    rf"|(?:from\s+)?(?P<start>{_DATE}|{_BARE_MONTH})\s*(?:[-\u2010-\u2015]+|\bto\b|\buntil\b|\bthrough\b)\s*(?P<end>{_DATE}|(?:{_NOW})\b))\)?", re.I)
_ONE_DATE = re.compile(rf"(?:^|[\s(|,])(?P<start>{_DATE})\)?\s*$", re.I)

_WORK = re.compile(r"(?:(?:professional|work|working|relevant|related|industry|employment|career|other|additional|selected|technical|internship|business)\s*(?:&|and)?\s*)*"
                   r"(?:experiences?|employment|work history|employment history|career history|history|internships?)", re.I)
_OTHER = re.compile(r"(?:\w+\s+){0,2}(?:education|skills?|projects?|certifications?|certificates|licenses|awards?|honou?rs|achievements|activities|"
                    r"volunteer(?:ing)?|service|leadership|involvement|interests|hobbies|summary|objective|profile|publications?|references|languages|"
                    r"coursework|affiliations|memberships|technologies|tools|extracurriculars?)(?:\s*(?:&|and|,|/)\s*\w+){0,3}(?:\s+experience)?", re.I)
_BULLET = re.compile(r"^\s*(?:[\u2022\u25cf\u25aa\u25e6\u2023\u2043\u00b7\u25a0\u25cb\u27a2\u2756\uf0b7\uf0a7*]|[-\u2013\u2014](?=\s)|o(?=\s+[A-Z]))\s*")
_TITLE = re.compile(r"\b(?:analyst|engineer|developer|manager|director|intern|internship|assistant|associate|specialist|coordinator|consultant|administrator|admin|"
                    r"representative|rep|technician|designer|architect|scientist|researcher|lead|supervisor|officer|clerk|cashier|server|bartender|barista|host|hostess|cook|chef|"
                    r"teacher|tutor|instructor|professor|nurse|aide|caregiver|driver|accountant|bookkeeper|auditor|advisor|adviser|agent|broker|buyer|planner|recruiter|"
                    r"writer|editor|producer|programmer|tester|operator|mechanic|electrician|carpenter|laborer|worker|lifeguard|counselor|therapist|president|"
                    r"head|chief|founder|owner|partner|fellow|trainee|apprentice|co-?op|member|ambassador|crew|staff|receptionist|secretary|paralegal|attorney|"
                    r"salesperson|sales|landscaper|caddie|caddy|janitor|custodian|mentor|coach|referee|contractor|freelancer|strategist|ceo|cto|cfo|coo|vp)\b", re.I)
_COMPANY = re.compile(r"\b(?:inc|llc|ltd|corp|corporation|company|co|group|university|college|school|hospital|clinic|bank|partners|solutions|technologies|systems|"
                      r"services|industries|restaurant|cafe|store|institute|foundation|agency|department|labs?|studios?|associates|consulting|holdings|enterprises)\b\.?", re.I)
_STATE = ("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA PR RI SC SD TN TX UT VT VA WA WV WI WY").split()
_PLACE = re.compile(rf"(?P<before>.*?)(?P<city>[A-Z][\w.'\u2019-]*(?:\s+[A-Z][\w.'\u2019-]*){{0,3}}),\s*(?P<state>{'|'.join(_STATE)})\b\.?(?:,?\s*(?:USA?|United States))?(?P<after>.*)$")
_REMOTE = re.compile(r"(?:^|[\s(|,])\(?(remote|hybrid)\)?\s*$", re.I)


@lru_cache(1)
def _cities() -> frozenset[str]:
    return frozenset(c.lower() for c in json.loads(CITIES.read_text(encoding="utf-8")))


def _parse(text: str) -> tuple[int, int] | None:
    """(year, month) with month 0 when only the year is given."""
    t = text.lower().strip()
    if m := re.match(r"([a-z]{3})[a-z]*\.?,?\s+(?:\d{1,2},?\s+)?(\d{4}|['\u2019]\d{2})$", t):
        return _year(m[2].strip("'\u2019")), _MONTHS.index(m[1]) + 1 if m[1] in _MONTHS else 0
    if m := re.match(r"(?:spring|summer|fall|autumn|winter),?\s+(\d{4})$", t):
        return int(m[1]), 0
    if m := re.match(r"(\d{1,2})\s?/\s?(?:\d{1,2}\s?/\s?)?(\d{4}|\d{2})$", t):
        return (_year(m[2]), int(m[1])) if 1 <= int(m[1]) <= 12 else None
    if m := re.match(r"(\d{4})(?:[-.](\d{2}))?$", t):
        return int(m[1]), int(m[2] or 0) if int(m[2] or 0) <= 12 else 0
    return None


def _year(y: str) -> int:
    return int(y) if len(y) == 4 else (2000 if int(y) <= (date.today().year + 10) % 100 else 1900) + int(y)


def _show(d: tuple[int, int] | None) -> str:
    return "" if not d else f"{d[1]:02d}/{d[0]}" if d[1] else str(d[0])


def _dates(line: str, today: date) -> tuple[re.Match, str, str, bool] | None:
    """(where, start, end, current) for the dates in a line."""
    if m := _RANGE.search(line):
        if m["since"]:
            start = _parse(m["since"])
            return (m, _show(start), "", True) if start else None
        end = _parse(m["end"])
        start = _parse(m["start"]) or (_parse(f"{m['start']} {end[0]}") if end else None)       # "June - August 2022"
        if not start or (end and end < (start[0], start[1] if end[1] else 0)):
            return None
        if not end:
            return m, _show(start), "", True
        # A planned end that hasn't come yet means the job is still going, as long as it has begun.
        begun, over = start <= (today.year, today.month), end < (today.year, today.month if end[1] else 0)
        current = begun and not over and (end[0] > today.year or (end[1] > today.month and end[0] == today.year))
        return m, _show(start), "" if current else _show(end), current
    return None


def _heading(line: str) -> str:
    """'work', 'other' or ''. Headings stand alone on a short line."""
    t = re.sub(r"[^\w&,/ ]+", " ", line).strip()
    if re.fullmatch(r"(?:\w ){3,}\w(?:\s{2,}(?:\w ){2,}\w)*", t):          # "E X P E R I E N C E"
        t = re.sub(r"(\w) (?=\w(?: |$))", r"\1", t)
    t = re.sub(r"\s+", " ", t).strip(" ,/&")
    if not t or len(t) > 50 or _BULLET.match(line):
        return ""
    if _WORK.fullmatch(t):
        return "work"
    return "other" if _OTHER.fullmatch(t) and (line.strip().isupper() or line.strip().istitle() or t[0].isupper() and len(t.split()) <= 4) else ""


def _split_place(text: str) -> tuple[str, str]:
    """(the rest, "City, ST" or "Remote")."""
    if m := _REMOTE.search(text):
        rest, place = _split_place(text[:m.start()].strip(" ,|("))
        return rest, place or m[1].title()
    m = _PLACE.match(text)
    if not m:
        return text, ""
    words = m["city"].split()
    # "Acme Corp Chicago, IL" with nothing between the two: the city is the longest ending that's a real place.
    n = next((i for i in range(len(words)) if f"{' '.join(words[i:])}, {m['state']}".lower() in _cities()), None)
    if n is None:
        n = len(words) - 1 if m["before"].strip() or len(words) > 2 else 0
    rest = " ".join([m["before"].strip(), *words[:n]]).strip()
    return f"{rest} | {m['after'].strip()}".strip(" |,-\u2013\u2014()"), f"{' '.join(words[n:])}, {m['state']}"


def _pieces(line: str) -> tuple[list[str], str]:
    rest, place = _split_place(line.strip())
    parts = re.split(r"\s*[|\u2022\u00b7\t]\s*|\s{3,}|\s+[-\u2010-\u2015@]+\s+|\s+at\s+(?=[A-Z])|,\s+(?!(?:inc|llc|ltd|co|corp|jr|sr|l\.l\.c)\b)", rest, flags=re.I)
    return [p.strip(" ,;:()|-\u2010\u2011\u2012\u2013\u2014\u2015") for p in parts if p and re.search(r"\w", p)], place


def _who(header: list[str]) -> dict[str, str]:
    """Title, employer and location from the lines that introduce a job."""
    lines, place = [], ""
    for line in header:
        parts, p = _pieces(line)
        place = place or p
        if parts:
            lines.append(parts)
    parts = [p for line in lines for p in line]
    title = next((p for p in parts if _TITLE.search(p) and not _COMPANY.search(p)), None) or next((p for p in parts if _TITLE.search(p)), None)
    if title:
        # A comma inside a title: "Manager, Data Analytics"
        i = parts.index(title)
        others = [p for p in parts if p is not title]
        employer = next((p for p in others if _COMPANY.search(p)), None) or next(iter(others[:i] if i and others else others), "")
    else:
        employer = next((p for p in parts if _COMPANY.search(p)), None) or (parts[0] if len(parts) == 1 else "")
        rest = [p for p in parts if p is not employer]
        title, employer = (rest[0] if rest else "", employer) if employer else (parts[0] if parts else "", parts[1] if len(parts) > 1 else "")
    return {"employer": employer[:300], "title": title[:300], "location": place[:300]}


def _is_header(line: str) -> bool:
    """Whether a line without a bullet could name a job or an employer, and isn't the rest of a sentence."""
    t = line.strip()
    return bool(t) and len(t) <= 110 and not _BULLET.match(line) and not t.endswith((".", ";", ",")) and (t[0].isupper() or t[0].isdigit())


def find_jobs(text: str, today: date | None = None) -> list[dict]:
    """Jobs in a resume, current ones first. Each has employer, title, location, start, end, current and description."""
    today = today or date.today()
    lines, inside, any_heading = [], False, False
    for raw in text.splitlines():
        line = re.sub(r" {4,}", "   ", raw.replace("\u00a0", " ").replace("\u200b", "").strip())
        kind = _heading(line) if line.strip() else ""
        if kind:
            inside = kind == "work"
            any_heading = any_heading or inside
            lines.append("")
            continue
        lines.append(line if inside else "")
    if not any_heading:
        return []       # without a work section, dates could belong to anything

    at = {}
    for i, line in enumerate(lines):
        if line and not _BULLET.match(line) and (d := _dates(line, today)) and len(line) - len(d[0][0]) <= 110:
            at[i] = d
    jobs, used, spans = [], -1, sorted(at)
    for n, i in enumerate(spans):
        where, start, end, current = at[i]
        limit = spans[n + 1] if n + 1 < len(spans) else len(lines)
        same = (lines[i][:where.start()] + "   " + lines[i][where.end():]).strip(" |,\u2022\u00b7\t-\u2013\u2014()")
        above, k = [], i - 1
        while k > used and len(above) < 2 and i - k <= 4:
            if not lines[k].strip():
                if above or not lines[k - 1 if k else 0].strip():
                    break
            elif _is_header(lines[k]):
                above.insert(0, lines[k])
            else:
                break
            k -= 1
        # A sentence that wraps can look like a heading. Once the title and employer are known, no more lines are needed.
        known = _who([same]) if same else {"title": "", "employer": ""}
        whole = bool(known["title"] and known["employer"])
        below, k = [], i + 1
        header = [same] if whole else above[-(1 if same else 2):] + [same] if same else above[:]
        while not whole and k < limit and len(below) < 2 and k - i <= 3:
            if not lines[k].strip():
                k += 1
                continue
            if not _is_header(lines[k]):
                break
            got = _who(header + below)
            if got["title"] and got["employer"] and got["location"]:
                break
            if got["title"] and got["employer"] and not _only_place(lines[k]):
                break
            below.append(lines[k])
            k += 1
        got = _who([h for h in header + below if h])
        if whole and not got["location"] and k < limit and lines[k].strip() and _only_place(lines[k]):
            got["location"] = _pieces(lines[k])[1]
            k += 1
        # Several roles under one employer: the later ones don't repeat its name.
        if got["title"] and not got["employer"] and jobs and not above:
            got["employer"], got["location"] = jobs[-1]["employer"], got["location"] or jobs[-1]["location"]
        body, used = _body(lines, k, limit)
        if got["title"] or got["employer"]:
            jobs.append({**got, "start": start, "end": end, "current": current, "description": body})
    return sorted(jobs[:MAX_JOBS], key=lambda j: not j["current"])


def _only_place(line: str) -> bool:
    parts, place = _pieces(line)
    return bool(place) and not parts


def _body(lines: list[str], start: int, limit: int) -> tuple[str, int]:
    """(what the person did, the last line that belongs to it)."""
    out, last, bulleted = [], start - 1, False
    for k in range(start, limit):
        line = lines[k].strip()
        if not line:
            continue
        if m := _BULLET.match(line):
            out.append("- " + line[m.end():].strip())
            bulleted, last = True, k
        elif out and out[-1] == "- ":           # the bullet came out on a line of its own
            out[-1] += line
            last = k
        elif out and (line[0].islower() or not out[-1].endswith((".", "!", ";")) and k + 1 < limit and _BULLET.match(lines[k + 1].strip() or " ")
                      or line.endswith(".") and bulleted):
            out[-1] += " " + line       # the rest of a bullet that wrapped
            last = k
        elif not bulleted and not _is_header(line):
            out.append(line)
            last = k
        else:
            break
    return re.sub(r"[ \t]+", " ", "\n".join(o for o in out if o != "- "))[:10_000], last


def best_jobs(texts: list[str], today: date | None = None) -> list[dict]:
    """The fullest reading, when a file's text can be pulled out in more than one order."""
    found = [find_jobs(t, today) for t in texts]
    return max(found, key=lambda jobs: sum(3 * bool(j["title"] and j["employer"]) + bool(j["description"]) for j in jobs), default=[])
