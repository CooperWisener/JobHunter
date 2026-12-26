"""Find required years of experience in a job description.

years_needed() returns the figure that decides whether you qualify: the highest
REQUIRED minimum ("5+ years analysis, 2+ years SQL" -> 5). Years that are only
preferred are used when nothing is required. Alternatives to a degree ("or 8
years in lieu of a degree") and company boasts ("our 15 years of experience")
are ignored.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

_NUM_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}
_W = "|".join(_NUM_WORDS)
_N = rf"(?:(?:{_W})\s*\(\s*)?\(?(\d{{1,2}}|{_W})\s*\)?"   # 5, five, five (5), (5
# "5 years", "3+ yrs", "0-2+ years", "three or more years", "five (5) plus years", "6 months"
_YEARS = re.compile(
    rf"(?<![\w$.,]){_N}\s*(\+|plus\b|or more\b)?(?:\s*(?:-|–|—|to)\s*{_N})?\s*(\+|plus\b|or more\b)?"
    r"\s*(years?|yrs?|months?)\b(\s+or\s+more\b)?", re.I)

MAX_PLAUSIBLE = 20      # "30 years in business" isn't a requirement
BACHELORS_YEARS = 4     # what a bachelor's counts for when a posting lets it replace experience

_MINIMUM = re.compile(r"(minimum|at least|min\.?|requires?|typically|experience required:?)\W*(?:of\W*)?$", re.I)
_ROLE_AFTER = re.compile(r"^\W*(?:in|as|of|working|with|doing|managing|using|defining|supporting|building)\b", re.I)
_NOT_EXPERIENCE = re.compile(
    r"^\W*(?:of\s+)?(?:college|age|old|school|study|education|degree|tuition|traineeship|contract|term|warranty|service)\b", re.I)
_BOAST = re.compile(r"\b(?:our|we have|we've|for (?:over|more than|nearly)|with (?:over|more than|nearly)|"
                    r"past|last|founded|vested|after|within|every|first|combined)\b[^.;]{0,25}$", re.I)
_ALTERNATIVE = re.compile(r"in lieu|in place of|substitut|instead of", re.I)
_ALTERNATIVE_AFTER = re.compile(r"^.{0,60}?(?:in lieu of|in place of|substitut|instead of)", re.I)
_ADVANCED_DEGREE = re.compile(r"^[^.;]{0,40}\bwith (?:an? )?(?:advanced|master|ph\.?d|doctora)", re.I)
_PREFERRED = re.compile(r"\b(?:preferred|preferably|ideally|nice[- ]to[- ]have|desired|desirable|a plus|bonus)\b", re.I)
# "2-3 years' experience in X preferred" but not "5+ years in X, ideally at a SaaS company"
_PREFERRED_AFTER = re.compile(r"^[^.;]{0,70}?\b(?:preferred|desired|desirable|a plus)\b", re.I)
_REQUIRED = re.compile(r"\b(?:required|requirements?|minimum|basic|must)\b", re.I)
_BACHELOR_SUB = re.compile(rf"bachelor\W{{0,2}}s?\s+degree\s+(?:may|can|will)\s+(?:be\s+)?substituted?\s+for\s+{_N}\s*years?", re.I)
_TOTAL_WITH_EDUCATION = re.compile(r"combination of education and[^.;]{0,40}\btotal", re.I)
_NONE_NEEDED = re.compile(r"\bno (?:prior |previous |work )*experience (?:is )?(?:required|necessary|needed)\b", re.I)


@dataclass(frozen=True)
class Years:
    low: float
    high: float | None = None
    plus: bool = False
    preferred: bool = False
    unit: str = "years"
    with_degree: bool = False   # already reduced because a bachelor's covers part of it

    def __str__(self) -> str:
        if self.unit == "months":
            text = f"{round(self.low * 12)} months"
        elif self.low == 0 and self.high is None:
            text = "None required"
        elif self.high is not None:
            text = f"{self.low:g}-{self.high:g} years"
        else:
            text = f"{self.low:g}{'+' if self.plus else ''} year{'' if self.low == 1 and not self.plus else 's'}"
        if self.with_degree:
            text += " with a bachelor's"
        return text + (" (preferred)" if self.preferred else "")


def _num(s: str) -> int:
    s = s.lower()
    return _NUM_WORDS[s] if s in _NUM_WORDS else int(s)


def _is_heading(line: str) -> bool:
    s = line.strip()
    if not s or len(s) > 80 or re.match(r"[*+\-•]\s", s):
        return False
    return s.startswith(("**", "#")) or s.rstrip("* ").endswith(":")


def find_years(text: str | None) -> list[Years]:
    """Every experience requirement found, in order of appearance."""
    if not text:
        return []
    text = text.replace("\\", "").replace("’", "'")
    m = _BACHELOR_SUB.search(text)
    degree_credit = _num(m.group(1)) if m else 0

    found: list[Years] = []
    preferred_section = False
    for line in text.split("\n"):
        if _is_heading(line):
            preferred_section = bool(_PREFERRED.search(line)) and not _REQUIRED.search(line)
        matches = list(_YEARS.finditer(line))
        for i, m in enumerate(matches):
            # Context stops at the neighbouring figure, so each number is judged on its own words.
            before = line[matches[i - 1].end() if i else 0:m.start()]
            after = line[m.end():matches[i + 1].start() if i + 1 < len(matches) else len(line)]
            sentence_after = re.split(r"[.;]\s", after, maxsplit=1)[0]
            low, high = _num(m.group(1)), _num(m.group(3)) if m.group(3) else None
            plus = bool(m.group(2) or m.group(4) or m.group(6))
            unit = "months" if m.group(5).lower().startswith("month") else "years"
            if high is not None and high < low:
                low, high = high, low

            if low > MAX_PLAUSIBLE or _NOT_EXPERIENCE.search(after) or _BOAST.search(before):
                continue
            if _ALTERNATIVE.search(before) or _ALTERNATIVE_AFTER.search(sentence_after) or _ADVANCED_DEGREE.search(after):
                continue
            says_experience = "experience" in sentence_after[:200].lower() or "experience" in before[-60:].lower()
            is_minimum = bool(plus or high is not None or _MINIMUM.search(before))
            if not says_experience and not (unit == "years" and is_minimum and _ROLE_AFTER.search(after)):
                continue

            if unit == "months":
                low, high = low / 12, None
            credit = BACHELORS_YEARS if _TOTAL_WITH_EDUCATION.search(before) else degree_credit
            if credit:
                low, high = max(low - credit, 0), None
            preferred = preferred_section or bool(
                _PREFERRED_AFTER.search(sentence_after) or _PREFERRED.search(before[-40:]))
            found.append(Years(low, high, plus, preferred, unit, bool(credit)))
    if not found and _NONE_NEEDED.search(text):
        found.append(Years(0))
    return found


def years_needed(text: str | None) -> Years | None:
    """The requirement that decides whether you qualify, or None if not stated."""
    yrs = find_years(text)
    required = [y for y in yrs if not y.preferred]
    return max(required or yrs, key=lambda y: y.low, default=None)
