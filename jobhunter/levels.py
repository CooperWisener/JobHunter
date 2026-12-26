"""Work out how senior a job is, and say why.

Evidence is checked strongest first; the first that applies wins:
  1. Title says so           "Junior ...", "Entry Level ...", "Senior ...", "Staff ..."
  2. Years of experience     "3+ years of experience" (cutoffs in config.py)
  3. Description says so     "this is an entry-level role", "recent graduates"
  4. Weaker title markers    "Analyst I / II / III", "Associate ..."
  5. LinkedIn's seniority tag
  6. Clues in the description + salary -> only ever a "Likely ..." level
Otherwise the level is "Unclear".
"""
from __future__ import annotations

import re
from collections.abc import Callable

from jobhunter.config import Settings
from jobhunter.dedupe import fuzzy_key
from jobhunter.experience import years_needed
from jobhunter.models import Job
from jobhunter.salary import PER_YEAR
from jobhunter.text import norm

ENTRY, LIKELY_ENTRY, UNCLEAR = "Entry", "Likely entry", "Unclear"
MID, LIKELY_EXPERIENCED, SENIOR = "Mid", "Likely experienced", "Senior"

# Titles are normalized first (lowercase, no punctuation).
_TITLE_SENIOR = re.compile(r"\b(senior|sr|staff|principal|lead|director|manager|supervisor|head|vp|vice president|architect)\b")
# Roles that aren't senior just because of their name.
_MANAGER_ROLES = re.compile(r"\b(?:case|care|account|project|product|program|property|community|office|"
                            r"customer success|social media|relationship|campaign) manager\b|\bstaff (?:nurse|rn|accountant)\b")
_ROLE_NAMES = {"director", "manager", "supervisor", "head", "architect"}
_TITLE_ENTRY = re.compile(r"\b(entry level|junior|jr|new grad|new graduate|recent graduate|graduate|apprentice|trainee|early career)\b")
_TITLE_MID = re.compile(r"\b(mid level|intermediate|experienced)\b")
_ROLE = r"(?:analyst|administrator|admin|consultant|specialist|associate|coordinator|level)"
_TITLE_NUMERAL = re.compile(rf"\b(?:{_ROLE}\s+(i|1|2|3|4|5)|(ii|iii|iv)|[el]([1-5]))\b")
_NUMERALS = {"i": 1, "ii": 2, "iii": 3, "iv": 4}
_TITLE_WEAK_ENTRY = re.compile(r"\b(associate|assistant analyst)\b")

_ROLE_WORD = r"(?:position|role|job|opportunity|analyst|administrator|consultant|candidate)"
_DESC_ENTRY = re.compile(
    rf"entry[- ]level\s+(?:[\w-]+\s+){{0,3}}?{_ROLE_WORD}|(?:position|career|job|experience|seniority) level\W{{0,6}}entry|"
    r"(?:recent|new) (?:college |university )?grad(?:uate)?s?\b|early[- ]career (?:professional|candidate|role|position|talent)", re.I)
_DESC_MID = re.compile(rf"mid[- ]level\s+(?:[\w-]+\s+){{0,3}}?{_ROLE_WORD}|position type\W{{0,40}}experienced", re.I)
_DESC_SENIOR = re.compile(rf"senior[- ]level\s+(?:[\w-]+\s+){{0,3}}?{_ROLE_WORD}", re.I)
# "mentor entry-level analysts" / "work with senior-level roles" describe other people.
_ABOUT_OTHERS = re.compile(
    r"\b(mentor\w*|coach\w*|train\w*|guid\w+|supervis\w+|lead\w*|manag\w+|support\w*|with|to|not an?)\b[^.\n]{0,30}$", re.I)

_LINKEDIN = {"internship": ENTRY, "entry level": ENTRY, "associate": ENTRY,
             "mid-senior level": MID, "director": SENIOR, "executive": SENIOR}

_ENTRY_CLUES = {
    "works under supervision": r"under (?:the )?(?:direct |close |general |immediate )?(?:supervision|guidance|direction) of|under (?:direct|close|general) supervision",
    "training provided": r"(?:training (?:will be |is )?provided|will train|on[- ]the[- ]job training|we(?:'ll| will) teach)",
    "eager to learn": r"(?:eager(?:ness)?|willing(?:ness)?|desire) to learn",
    "basic knowledge": r"\b(?:basic|foundational|introductory) (?:knowledge|understanding|familiarity|skills|proficiency)",
    "coursework or internships count": r"\b(?:coursework|internships?|academic projects?)\b",
    "high school diploma": r"high school diploma|\bGED\b",
    "follows set procedures": r"(?:established|documented|defined) (?:procedures|guidance|processes)|level 1\b",
}
_EXPERIENCED_CLUES = {
    "mentors others": r"\bmentor(?:s|ing)?\b (?:junior|other|team|staff|analysts)|\bcoach(?:es|ing)? (?:junior|team|staff|analysts)",
    "leads work": r"\bleads? (?:and|the|cross|complex|design|project|initiatives|end)",
    "deep expertise": r"\b(?:deep|expert|extensive|advanced|significant|strong prior) (?:understanding|knowledge|experience|expertise|proficiency)|subject matter expert",
    "proven track record": r"\b(?:proven|demonstrated) (?:track record|experience|success|expertise)",
    "sets strategy": r"\b(?:drive|driving|define|defining|shape|develop) (?:the )?(?:\w+ )?strateg",
}
_ENTRY_CLUES = {k: re.compile(v, re.I) for k, v in _ENTRY_CLUES.items()}
_EXPERIENCED_CLUES = {k: re.compile(v, re.I) for k, v in _EXPERIENCED_CLUES.items()}
CLUES_NEEDED = 2            # one side must lead by this many to call it
HIGH_START_PAY = 95_000     # starting pay at/above this counts as an "experienced" clue
VERY_HIGH_START_PAY = 120_000  # ...and at/above this it's enough on its own
LOW_TOP_PAY = 65_000        # top pay at/below this counts as an "entry" clue


def _description_says(pattern: re.Pattern, text: str) -> str | None:
    for m in pattern.finditer(text):
        if not _ABOUT_OTHERS.search(text[max(0, m.start() - 60):m.start()]):
            return " ".join(m.group(0).split())
    return None


def _numeral(title: str) -> tuple[int, str] | None:
    m = _TITLE_NUMERAL.search(title)
    if not m:
        return None
    raw = next(g for g in m.groups() if g)
    return _NUMERALS.get(raw) or int(raw), m.group(0).split()[-1].upper()


def _from_clues(job: Job, text: str) -> tuple[str, str]:
    entry = [name for name, p in _ENTRY_CLUES.items() if p.search(text)]
    exp = [name for name, p in _EXPERIENCED_CLUES.items() if p.search(text)]
    rate = PER_YEAR.get(job.interval or "")
    if rate and job.min_amount and job.min_amount * rate >= HIGH_START_PAY:
        exp.append(f"pay starts at ${job.min_amount * rate:,.0f}")
    if rate and job.max_amount and job.max_amount * rate <= LOW_TOP_PAY:
        entry.append(f"pay tops out at ${job.max_amount * rate:,.0f}")
    lead = len(exp) - len(entry)
    if rate and job.min_amount and job.min_amount * rate >= VERY_HIGH_START_PAY:
        lead += 1
    if -lead >= CLUES_NEEDED:
        return LIKELY_ENTRY, "Clues: " + ", ".join(entry)
    if lead >= CLUES_NEEDED:
        return LIKELY_EXPERIENCED, "Clues: " + ", ".join(exp)
    return UNCLEAR, "No level or years stated" if text else "No description available"


def _senior_word(title: str, searched: str) -> str | None:
    """The word that marks a title as senior, unless it's just the name of the role."""
    role = _ROLE_NAMES & set(norm(searched).split())
    for m in _TITLE_SENIOR.finditer(_MANAGER_ROLES.sub(" ", title)):
        if m.group(1) not in role:
            return m.group(1)
    return None


def classify(job: Job, s: Settings) -> tuple[str, str, str]:
    """(level, why, experience needed) for one job."""
    title = norm(job.title)
    text = (job.description or "").replace("\\", "").replace("’", "'")
    years = years_needed(job.description)
    needed = str(years) if years else "Not listed"

    if word := _senior_word(title, s.searched_title):
        return SENIOR, f"Title: '{word}'", needed
    if m := _TITLE_ENTRY.search(title):
        return ENTRY, f"Title: '{m.group(1)}'", needed
    if years:
        level = ENTRY if years.low <= s.entry_max_years else SENIOR if years.low >= s.senior_min_years else MID
        return level, f"Description: {years}", needed
    for level, pattern in ((SENIOR, _DESC_SENIOR), (MID, _DESC_MID), (ENTRY, _DESC_ENTRY)):
        if quote := _description_says(pattern, text):
            return level, f"Description: '{quote}'", needed
    if m := _TITLE_MID.search(title):
        return MID, f"Title: '{m.group(1)}'", needed
    if num := _numeral(title):
        level = ENTRY if num[0] == 1 else SENIOR if num[0] >= 4 else MID
        return level, f"Title: level {num[1]}", needed
    if m := _TITLE_WEAK_ENTRY.search(title):
        return ENTRY, f"Title: '{m.group(1)}'", needed
    if tag := _LINKEDIN.get((job.job_level or "").lower()):
        return tag, f"LinkedIn: {job.job_level}", needed
    return (*_from_clues(job, text), needed)


def set_levels(jobs: list[Job], settings_for: Callable[[Job], Settings]) -> None:
    """Set each job's level. A copy with no usable info borrows the level from the
    same job on another site, so it can't slip past the level filter as "Unclear"."""
    known: dict[str, Job] = {}
    for job in jobs:
        job.level, job.level_basis, job.experience_needed = classify(job, settings_for(job))
        if job.level != UNCLEAR:
            known.setdefault(fuzzy_key(job), job)
    for job in jobs:
        if job.level == UNCLEAR and (twin := known.get(fuzzy_key(job))):
            job.level, job.experience_needed = twin.level, twin.experience_needed
            job.level_basis = f"{twin.level_basis} (from {twin.source} copy)"
