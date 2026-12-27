"""Read the degree a job requires from its description.

Only a clear requirement counts. "Master's preferred", "Bachelor's or Master's" and "Master's or equivalent
experience" all leave the job open to someone without one, so none of them is a master's requirement.
When the wording is unclear, no degree is given.
"""
from __future__ import annotations

import re
from functools import lru_cache
from typing import NamedTuple

BACHELORS, MASTERS, DOCTORATE = "Bachelor's", "Master's", "Doctorate"


class Degree(NamedTuple):
    name: str = ""      # the lowest degree that's enough, or "" if none is clearly required
    quote: str = ""     # the words it came from


_FIELD = r"(?:arts|science|engineering|business|public|health|accounting|finance|education|social|information|statistics|economics)"
# "Master" alone is usually Scrum Master or master data, and "MS" is usually Microsoft.
_MASTER = re.compile(
    r"(?<!item )(?<!data )(?<!customer )(?<!vendor )(?<!material )(?<!product )(?<!scrum )(?<!ground )"
    rf"\bmaster'?s'?(?!\s+(?:data|in the art))\b(?=\s*(?:'|degree|level|in\b|of\b|or\b|and\b|/|,|\(|with\b|required|\+|\*|\.|;|:|$))"
    rf"|\bmaster degree|\bmasters? of {_FIELD}|\bmasters?-level (?:degree|education)"
    r"|\bM\.\s?(?:S|A|Sc|Eng)\b\.?|\bMSc\b|\b(?:MS|MA)(?= (?:degree|in [A-Z])|\s?/\s?(?:MA|MBA|Ph)|,? or Ph)|\bMBA\b"
    r"|\b(?:advanced|graduate|post-?graduate) (?:\w+ )?degree\b", re.I)
_DOCTOR = re.compile(r"\bph\.?\s?d\b|\bdoctora(?:te|l)\b|\bdoctor of\b|\bjuris doctor\b|\bJ\.D\.", re.I)
_BACHELOR = re.compile(
    rf"\bbachelor|\bbaccalaureate|\bB\.\s?(?:S|A|Sc|B\.A)\b|\bBSc\b|\b(?:BS|BA|BBA)\b(?=[ /,.;:)]|$)|\bundergrad\w*"
    rf"|\b(?:4|four)[- ]years?(?: \w+)? degree|\b(?:college|university)(?: or \w+)? degree", re.I)
_LOWER = re.compile(r"\bassociate's\b|\bassociates? degree|\bassociate'?s? (?:of|in)\b|\bhigh school|\bGED\b|\b(?:2|two)[- ]year degree|\bdiploma\b", re.I)

_NICE = re.compile(r"\bprefer|\bplus\b|\bdesir(?:ed|able)|\bbonus\b|\bideal|\bnice[- ]to[- ]have|\basset\b|\badvantage|\bhelpful\b|\ba benefit\b|\bencouraged|\bwelcome|\bnot required|\boptional|\bstrongly considered", re.I)
_MUST = re.compile(r"\brequire|\bmust\b|\bminimum\b|\bmandatory\b|\bneed(?:ed)?\b", re.I)
# Another way in, such as experience instead of the degree.
_INSTEAD = re.compile(
    r"\bin lieu\b|\bsubstitut|\bmay be considered|\binstead of|\bequivalent (?:\w+[ ,/]+){0,4}?(?:experience|combination|background|training)"
    r"|\bcombination of|\bor (?:an? )?(?:\w+ ){0,3}?(?:experience|equivalen(?:t|cy)\b(?! degree))|\bor (?:at least )?\d+\+? years"
    r"|\bexperience\b[^.;]*?,? or (?:an? )?(?:master|advanced|graduate|mba|ph)", re.I)
# The degree belongs to someone or something else.
_ABOUT = re.compile(r"\bgraduates\b|\bprograms?\b(?! degree)|\btuition|\breimburse|\bwe offer|\bstudents?\b|\bour team|\bscrum\b|\bcertified\b|\bfaculty\b|\bbenefit eligible|\bcompensation\b", re.I)

# Most lines have none of these, and checking for them first is much quicker.
_HINT_WORDS = ("degree", "master", "mba", "bachelor", "baccal", "undergrad", "doctor", "phd", "ph.d", "diploma", "high school", "associate")
_HINT_LETTERS = re.compile(r"\b(?:[BM]\. ?[SAEB]|BS|BA|BBA|BSc|MSc|MS|MA|GED|J\.D|Ph)\b")
_BULLET = re.compile(r"^\s*(?:[*•·▪‣◦+-]|\d+[.)])\s+")
_WANTED = re.compile(r"\bqualif|\brequire|\beducation|\bcredential|\bwhat you(?:'ll)? (?:bring|need|have)|\bwho you are|\babout you|\byou have|\bskills|\bmust[- ]have|\bexperience|\blooking for|\bcandidate", re.I)


_PLAIN_HEADING = re.compile(r"(?i)(?:(?:additional|other|minimum|basic|required|preferred|desired|and|or|job|[/&]) ?)*(?:qualifications?|requirements?|education|nice[- ]to[- ]haves?)$")
# These divide up a section rather than start a new one, so under "Preferred" they're still only preferred.
_SUBHEADING = re.compile(r"(?i)^(?:education|(?:work |related )?experience|skills|knowledge|certifications?|licen[sc]es?|training|other|[ ,/&]|and)+:?$")


_SENTENCES = re.compile(r"(?<=[.;!?])(?<!\b[A-Za-z]\.)\s+(?=[A-Z(])")       # but not after the dots in "B.S."


def _mentions_degree(text: str) -> bool:
    low = text.lower()
    return any(w in low for w in _HINT_WORDS) or bool(_HINT_LETTERS.search(text))


def _only_preferred(part: str, bachelor: re.Match) -> bool:
    """Whether "preferred" is said of the bachelor's itself, as opposed to a master's mentioned after it."""
    if re.search(r"prefer", part[:bachelor.start()], re.I):
        return True
    own = re.split(r"[;.] |(?<!not )\brequired\b", part[bachelor.end():], maxsplit=1, flags=re.I)[0]
    other = _MASTER.search(own) or _DOCTOR.search(own)
    return bool(_NICE.search(own[:other.start()] if other else own))


def _tidy(line: str) -> str:
    return " ".join(re.sub(r"[*_#`]+", " ", line).split())


def _is_heading(raw: str, line: str) -> bool:
    if _BULLET.match(raw) and not re.match(r"^\s*\*\*", raw):
        return False
    if len(line) > 70:
        return False
    marked = bool(re.match(r"^\s*(?:#|\*\*.*(?:\*\*\w?|:)\s*$)", raw)) or line.endswith(":") or line.isupper() or bool(_PLAIN_HEADING.match(line))
    return marked and not re.search(r"[.;]\s", line)


@lru_cache(maxsize=4096)
def degree_needed(description: str | None) -> Degree:
    text = (description or "").replace("\\", "").replace("’", "'").replace("`", "'").replace("‘", "'")
    if not _mentions_degree(text):
        return Degree()
    if "</" in text or "<li" in text:
        text = re.sub(r"<[^>]{1,200}>", "", re.sub(r"(?i)<(?:/p|/ul|/h\d|/div|br)\b[^>]*>", "\n", re.sub(r"(?i)<li\b[^>]*>", "\n* ", text)))
    optional = wanted = False           # what the heading above says about this part of the listing
    required: dict[str, str] = {}       # degree -> the words that ask for it
    open_to_less = False                # somewhere the listing accepts less than a master's
    lines = [(raw, _tidy(raw)) for raw in text.split("\n")]
    lines = [(raw, line) for raw, line in lines if re.search(r"\w", line)]
    for i, (raw, line) in enumerate(lines):
        hint = _mentions_degree(line)
        grad = hint and (_MASTER.search(line) or _DOCTOR.search(line))
        less = hint and (_BACHELOR.search(line) or _LOWER.search(line))
        if _is_heading(raw, line):
            optional = bool(_NICE.search(line)) or (optional and bool(_SUBHEADING.match(line)))
            wanted = bool(_WANTED.search(line))
            if not (grad or less):
                continue
        if not (grad or less):
            continue
        # A line can cover several things, so look only at the sentences about degrees.
        parts = [s for s in _SENTENCES.split(line) if any(p.search(s) for p in (_MASTER, _DOCTOR, _BACHELOR, _LOWER))]
        for part in parts:
            master, doctor = _MASTER.search(part), _DOCTOR.search(part)
            bachelor, lower = _BACHELOR.search(part), _LOWER.search(part)
            if _ABOUT.search(part) and not _MUST.search(part):
                continue
            nice = optional or bool(_NICE.search(part))
            instead = bool(_INSTEAD.search(line if len(line) <= 300 else part))
            # "or" / "and" on a line of its own, or starting the next line, joins this line to its neighbour.
            after = lines[i + 1][1].lower() if i + 1 < len(lines) else ""
            if re.match(r"^or\b", after) and not (_MASTER.search(after) or _DOCTOR.search(after)):
                instead = True
            asked = wanted or bool(_BULLET.match(raw)) or bool(_MUST.search(part)) or len(part) <= 60
            if bachelor or lower:
                open_to_less = open_to_less or asked
                if bachelor and not lower and asked and not instead and not (optional or _only_preferred(part, bachelor)):
                    required.setdefault(BACHELORS, part)
            elif (master or doctor) and asked and not nice and not instead:
                required.setdefault(MASTERS if master else DOCTORATE, part)
    for name in (BACHELORS, MASTERS, DOCTORATE):
        if name in required and not (name != BACHELORS and open_to_less):
            q = required[name].strip(" +-•·▪‣◦;")
            return Degree(name, q if len(q) <= 160 else q[:157].rstrip() + "...")
    return Degree()
