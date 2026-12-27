"""Decides whether a listing is a job someone has already applied to.

Sure: the same link, or the same job title, company and place. Those are marked as applied.
Unsure: the same company with a similar title, or details missing on one side. Those get a caution sign, and the
person can say which it is. Anything that clearly differs, such as another city or level, isn't mentioned.
"""
from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable
from datetime import date
from functools import lru_cache
from urllib.parse import parse_qs, urlsplit

from rapidfuzz import fuzz

from jobhunter.dedupe import norm_company, norm_title, opening_key, url_key
from jobhunter.matching import words
from jobhunter.text import norm

_STATES = dict(zip(
    "alabama alaska arizona arkansas california colorado connecticut delaware florida georgia hawaii idaho illinois indiana iowa kansas kentucky "
    "louisiana maine maryland massachusetts michigan minnesota mississippi missouri montana nebraska nevada new-hampshire new-jersey new-mexico "
    "new-york north-carolina north-dakota ohio oklahoma oregon pennsylvania rhode-island south-carolina south-dakota tennessee texas utah vermont "
    "virginia washington west-virginia wisconsin wyoming district-of-columbia".replace("-", "_").split(),
    "al ak az ar ca co ct de fl ga hi id il in ia ks ky la me md ma mi mn ms mo mt ne nv nh nj nm ny nc nd oh ok or pa ri sc sd tn tx ut vt va wa "
    "wv wi wy dc".split()))
_CITIES = {"nyc": "new york", "new york city": "new york", "sf": "san francisco", "la": "los angeles", "dc": "washington",
           "philly": "philadelphia", "saint louis": "st louis", "saint paul": "st paul"}
_ANYWHERE = {"remote", "anywhere", "wfh", "virtual", "telecommute", "nationwide"}
_PLACE_NOISE = {"united", "states", "usa", "us", "greater", "area", "metropolitan", "metro", "region", "hybrid", "onsite", "on", "site", "in", "office", "downtown", "of", "city"}
# A title with one of these is a different job from the same title without it.
_RANK = {"senior": "senior", "sr": "senior", "lead": "lead", "principal": "lead", "staff": "lead", "head": "head", "director": "head", "vp": "head",
         "chief": "head", "manager": "manager", "mgr": "manager", "junior": "junior", "jr": "junior", "intern": "intern", "internship": "intern", "apprentice": "intern"}
_ID = re.compile(r"\d{5,}|[0-9a-f]{8}-[0-9a-f]{4}-|[0-9a-f]{12,}", re.I)


@lru_cache(maxsize=20_000)
def link_key(link: str) -> str:
    """The same for every address that leads to one listing. Empty for a home or careers page, which isn't one job."""
    if not link:
        return ""
    u = urlsplit(link.strip())
    host, query = u.netloc.lower().removeprefix("www."), {k.lower(): v[0] for k, v in parse_qs(u.query).items()}
    if "linkedin." in host and (current := query.get("currentjobid", "")).isdigit():
        return f"linkedin.com/jobs/view/{current}"
    if "indeed." in host and (key := query.get("jk") or query.get("vjk")):
        return f"indeed.com/viewjob?jk={key}"
    if "glassdoor." in host and (key := query.get("jl") or (re.search(r"JV_.*?KO\d+,\d+_KE\d+,\d+.*?jl=(\d+)", link) or [None, None])[1]):
        return f"glassdoor jl={key}"
    if key := query.get("gh_jid") or ("greenhouse.io" in host and (re.search(r"/jobs/(\d+)", u.path) or [None, None])[1]):
        return f"greenhouse {key}"
    key = re.sub(r"/(apply|application|thanks|confirmation)$", "", url_key(link))
    return key if _ID.search(key) else ""


@lru_cache(maxsize=20_000)
def _places(text: str) -> tuple[tuple[str, str], ...]:
    """'Chicago, Illinois 60601 or Remote' -> (chicago, il), (remote, )."""
    out = []
    for part in re.split(r"\s*(?:;|/|\||(?<!,)\s(?:or|and)\s|\(|\)|\n)\s*", text.lower()):
        names = re.sub(r"\d+", " ", part)
        for state in ("new hampshire", "new jersey", "new mexico", "north carolina", "north dakota", "rhode island", "south carolina", "south dakota",
                      "west virginia", "district of columbia"):
            names = names.replace(state, state.replace(" ", "_"))
        pieces = [" ".join(w for w in re.sub(r"[^a-z_]+", " ", p).split()) for p in names.split(",")]
        if pieces and pieces[0] in _CITIES:     # only the first: in "New Orleans, LA" it's a state
            pieces[0] = _CITIES[pieces[0]]
        pieces = [p for p in (" ".join(w for w in p.split() if w not in _PLACE_NOISE) for p in pieces) if p]
        if any(w in _ANYWHERE for p in pieces for w in p.split()):
            out.append(("remote", ""))
            pieces = [p for p in (" ".join(w for w in p.split() if w not in _ANYWHERE) for p in pieces) if p]
        if not pieces:
            continue
        *city, last = pieces
        state = _STATES.get(last) or (last if last in _STATES.values() else "")
        if not city and last in ("washington", "new york"):       # could be the city or the state
            out += [(last, ""), ("", "wa" if last == "washington" else "ny")]
        elif state and not city:
            out.append(("", state))
        elif state:
            out.append((_CITIES.get(city[-1], city[-1]), state))
        elif (spaced := last.rsplit(" ", 1)) and len(spaced) == 2 and not city and (s := _STATES.get(spaced[1]) or (spaced[1] if spaced[1] in _STATES.values() else "")):
            out.append((spaced[0], s))       # "Chicago IL"
        else:
            out.append(((city or [last])[0], ""))
    return tuple(dict.fromkeys(out))


@lru_cache(maxsize=50_000)
def same_place(a: str, b: str) -> bool | None:
    """None if it can't be told, because one doesn't say or only one is remote."""
    here, there = _places(a), _places(b)
    if not here or not there:
        return None
    unsure = False
    for city, state in here:
        for other, its_state in there:
            if city == other and city and (state == its_state or not state or not its_state):
                return True
            if "remote" in (city, other) or ((not city or not other) and state == its_state):
                unsure = True
    return None if unsure else False


@lru_cache(maxsize=50_000)
def same_company(a: str, b: str) -> bool | None:
    """None if one may be a longer or misspelled form of the other: "Amazon" and "Amazon Web Services"."""
    a, b = norm_company(a), norm_company(b)
    if not a or not b:
        return False
    if a.replace(" ", "") == b.replace(" ", ""):
        return True
    short, long = sorted((a.split(), b.split()), key=len)
    if long[:len(short)] == short and len(" ".join(short)) >= 3:
        return None
    return None if min(len(a), len(b)) >= 5 and a[0] == b[0] and fuzz.ratio(a, b) >= 88 else False


@lru_cache(maxsize=50_000)
def same_title(a: str, b: str) -> bool | None:
    """None if they're worded differently but could be one job: "Data Analyst II" and "Data Analyst, Marketing"."""
    if norm_title(a) == norm_title(b):
        return True
    rank = lambda t: {_RANK[w] for w in norm(t).split() if w in _RANK}        # noqa: E731
    if rank(a) != rank(b):
        return False
    here, there = set(words(a)), set(words(b))
    short, long = sorted((here, there), key=len)
    if here == there or (short <= long and len(short) >= 2 and len(long) - len(short) <= 3):
        return None
    return None if fuzz.token_sort_ratio(" ".join(sorted(here)), " ".join(sorted(there))) >= 88 else False


def same_job(a: dict, b: dict) -> bool | None:
    """True, False, or None if it might be."""
    if (key := link_key(a["link"])) and key == link_key(b["link"]):
        return True
    company = same_company(a["company"], b["company"])
    if company is False:
        return False
    if not a["title"] or not b["title"]:
        return None if company else False       # "applied to Acme", without saying for what
    title, place = same_title(a["title"], b["title"]), same_place(a["location"], b["location"])
    if title is False or place is False:
        return False
    return True if company and title and place else None


class Finder:
    """Looks listings up in the jobs someone applied to."""

    def __init__(self, applications: Iterable[dict], answers: Iterable[dict] = ()) -> None:
        self.all = list(applications)
        self._by_id, self._by_link, self._by_opening, self._by_company = {}, {}, {}, {}
        for a in reversed(self.all):        # so the newest wins
            self._by_id[a["id"]] = a
            if key := link_key(a["link"]):
                self._by_link[key] = a
                self._by_id[hashlib.sha1(key.encode()).hexdigest()[:12]] = a      # how searches number their listings
            if a["opening"]:
                self._by_opening[a["opening"]] = a
        for a in self.all:
            self._by_company.setdefault(a["company"], []).append(a)
        self._yes, self._no = {}, set()
        for x in answers:       # what the person said about the unsure ones
            for key in filter(None, (x["job_id"], x["opening"])):
                if x["same"]:
                    self._yes[key] = self._by_id.get(x["application_id"])
                else:
                    self._no.add((x["application_id"], key))

    def look_up(self, job: dict) -> tuple[dict | None, dict | None]:
        """(the application for this job, one that might be for it). At most one of them."""
        opening = opening_of(job)
        denied = lambda a: (a["id"], job["id"]) in self._no or (a["id"], opening) in self._no        # noqa: E731
        for sure in (self._yes.get(job["id"]), self._yes.get(opening), self._by_id.get(job["id"]),
                     self._by_link.get(link_key(job["link"])), self._by_opening.get(opening)):
            if sure and not denied(sure):
                return sure, None
        maybe = None
        for company, theirs in self._by_company.items():
            if same_company(company, job["company"]) is False:
                continue
            for a in theirs:
                if denied(a):
                    continue
                verdict = same_job(a, job)
                if verdict:
                    return a, None
                if verdict is None and (maybe is None or (a["title"] and not maybe["title"])):
                    maybe = a
        return None, maybe


def opening_of(job: dict) -> str | None:
    """The same opening has the same key on every site. None if there isn't enough to tell openings apart."""
    return opening_key(job["title"], job["company"], job["location"]) if job["company"] and job["title"] else None


def already_listed(new: dict, listed: Iterable[dict]) -> bool:
    """Whether an imported job is in the list already. Applying to one job again months later counts as another."""
    for a in listed:
        same = same_job(a, new)
        if not same and not new["location"] and not a["location"] and same_company(a["company"], new["company"]):
            same = same_title(a["title"], new["title"])     # neither says where, so there's nothing to tell them apart
        if same and (not a["applied_on"] or not new["applied_on"] or abs(_days(a["applied_on"]) - _days(new["applied_on"])) <= 30):
            return True
    return False


def _days(day: str) -> int:
    return date.fromisoformat(day).toordinal()
