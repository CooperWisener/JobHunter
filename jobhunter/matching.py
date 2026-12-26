"""Score how close a job title is to the title someone searched for (0-100).

Each word of the search is looked for in the job title: exact words (or typos of
them) earn full credit, related words ("developer" / "engineer") earn part of it.
Words that say what the job is about count for more than general role words, so
"Salesforce Consultant" is closer to "Salesforce Analyst" than to "Tax Consultant".
Level words ("Senior", "II") are ignored; the level filter deals with those.
"""
from __future__ import annotations

import re
from functools import lru_cache

from rapidfuzz import fuzz

from jobhunter.text import norm

CLOSENESS = {"close": 85, "similar": 68, "broad": 50}   # lowest score kept

_ROLE_WEIGHT, _QUALIFIER_WEIGHT, _TOPIC_WEIGHT = 1.0, 0.8, 1.6
_RELATED_CREDIT = 0.6
_COVERAGE_SHARE = 0.85      # the rest rewards titles with few extra words
_TYPO_RATIO = 84

_IGNORED = set(
    "senior sr junior jr lead principal staff entry level mid i ii iii iv v 1 2 3 4 5 l1 l2 l3 e1 e2 e3 "
    "remote hybrid onsite us usa a an and of the for in to with at or full part time fulltime parttime "
    "w2 contract temporary temp job jobs position role opening hiring".split())

# Short forms and spelling variants -> one standard wording.
_EXPAND = {
    "admin": "administrator", "administration": "administrator", "admins": "administrator",
    "bi": "business intelligence", "dev": "developer", "devs": "developer", "eng": "engineer",
    "swe": "software engineer", "sde": "software engineer", "sysadmin": "systems administrator",
    "mgr": "manager", "asst": "assistant", "rep": "representative", "reps": "representative",
    "acct": "accountant", "qa": "quality assurance", "hr": "human resources", "ux": "user experience",
    "ui": "user interface", "ml": "machine learning", "ai": "artificial intelligence",
    "it": "information technology", "rn": "registered nurse", "lpn": "licensed practical nurse",
    "cna": "certified nursing assistant", "pa": "physician assistant", "sfdc": "salesforce",
    "sfmc": "salesforce marketing cloud", "fe": "frontend", "be": "backend",
    "swes": "software engineer", "emt": "emergency medical technician", "cs": "customer service",
}
_PHRASES = {"front end": "frontend", "back end": "backend", "full stack": "fullstack",
            "help desk": "helpdesk", "web site": "website", "health care": "healthcare"}

_ROLES = set(
    "analyst specialist consultant administrator engineer developer programmer manager coordinator "
    "representative associate assistant technician supervisor director officer agent advisor architect "
    "operator clerk executive professional expert intern worker helper planner strategist".split())
_QUALIFIERS = set("registered certified licensed general practical systems system services service solutions "
                  "business technical functional professional information technology".split())

# Words in the same group earn part credit for each other.
_RELATED = [set(g.split()) for g in (
    "analyst specialist analysis analytics",
    "administrator specialist coordinator",
    "developer engineer programmer engineering development architect",
    "consultant advisor specialist analyst consulting",
    "representative associate agent specialist advisor",
    "coordinator assistant specialist planner",
    "manager supervisor director management coordinator",
    "technician mechanic installer repair",
    "assistant aide clerk secretary receptionist",
    "data reporting analytics intelligence insights",
    "software application applications web backend frontend fullstack",
    "salesforce crm",
    "nurse nursing", "accountant accounting bookkeeper bookkeeping",
    "electrician electrical", "plumber plumbing", "teacher instructor educator teaching tutor",
    "cook chef culinary", "driver driving", "recruiter recruiting recruitment talent",
    "designer design", "writer editor copywriter content", "marketing advertising",
    "sales selling", "financial finance", "lawyer attorney counsel", "carpenter carpentry",
    "warehouse logistics fulfillment", "scientist science researcher research",
    "helpdesk support desk", "therapist therapy", "caregiver aide",
)]
_VOCAB = _ROLES | _QUALIFIERS | set().union(*_RELATED)
# Other common title words, known only so that misspellings of them can be fixed.
_SPELLING = _VOCAB | set(
    "account business project product program customer security network database mechanical civil chemical "
    "industrial electronics biomedical aerospace environmental structural pharmacist pharmacy dental dentist "
    "hygienist medical physician surgical veterinary laboratory radiology respiratory physical occupational "
    "social counselor psychologist construction maintenance welder machinist janitor custodian landscaper "
    "painter roofer plumber forklift delivery dispatcher production manufacturing quality inspector safety "
    "retail cashier merchandiser restaurant bartender server waitress hostess baker barista housekeeper "
    "graphic video photographer journalist translator librarian paralegal legal compliance auditor audit "
    "payroll treasury banker underwriter insurance claims estate property purchasing procurement buyer supply "
    "operations administrative executive personal office front school elementary principal professor "
    "machine learning artificial cloud mobile game cyber cybersecurity statistician economist actuary "
    "biologist chemist analytical planer physicist geologist firefighter paramedic officer police guard flight attendant pilot "
    "truck warehouse stylist cosmetologist trainer fitness coach nutritionist dietitian childcare nanny".split())


def _singular(w: str) -> str:
    keep = w.endswith(("ss", "us", "is", "ics")) or w in _VOCAB or len(w) < 5
    return w if keep or not w.endswith("s") else w[:-1]


@lru_cache(maxsize=4096)
def words(title: str) -> tuple[str, ...]:
    """Standardized words of a title, without level words. 'Sr. SFDC Admin II' -> salesforce, administrator."""
    text = f" {norm(title)} "
    for phrase, one in _PHRASES.items():
        text = text.replace(f" {phrase} ", f" {one} ")
    out: list[str] = []
    for w in text.split():
        if w in _IGNORED:
            continue
        out += [x for x in _EXPAND.get(w, _singular(w)).split() if x not in out]
    return tuple(out) or tuple(norm(title).split())   # someone searched just "Lead"


@lru_cache(maxsize=1024)
def _fix_typo(w: str) -> str:
    """'anaylst' -> 'analyst'. Leaves alone words that just have a different ending ('analysts')."""
    if w in _SPELLING or len(w) < 5:
        return w
    best = max(sorted(_SPELLING), key=lambda v: fuzz.ratio(w, v))
    different_ending = w.startswith(best) or best.startswith(w)
    return best if fuzz.ratio(w, best) >= _TYPO_RATIO and best[0] == w[0] and not different_ending else w


def fix_spelling(title: str) -> str:
    """Correct common misspellings before searching, because the job sites find nothing for them."""
    def fix(m: re.Match) -> str:
        word, fixed = m.group(0), _fix_typo(m.group(0).lower())
        return word if fixed == word.lower() else fixed.title() if word[0].isupper() else fixed
    return re.sub(r"[A-Za-z]+", fix, title)


def _weight(w: str) -> float:
    return _ROLE_WEIGHT if w in _ROLES else _QUALIFIER_WEIGHT if w in _QUALIFIERS else _TOPIC_WEIGHT


def _credit(want: str, title_word: str) -> float:
    if want == title_word:
        return 1.0
    if min(len(want), len(title_word)) >= 5 and want[0] == title_word[0] and fuzz.ratio(want, title_word) >= _TYPO_RATIO:
        return 0.95
    return _RELATED_CREDIT if any(want in g and title_word in g for g in _RELATED) else 0.0


def title_match(search: str, job_title: str) -> int:
    """0-100: how close job_title is to what was searched for."""
    want = tuple(dict.fromkeys(_fix_typo(w) for w in words(search)))
    have = words(job_title)
    if not want or not have:
        return 0
    total = sum(map(_weight, want))
    covered = sum(_weight(w) * max(_credit(w, h) for h in have) for w in want) / total
    used = sum(_weight(h) * max(_credit(w, h) for w in want) for h in have) / sum(map(_weight, have))
    return round(100 * covered * (_COVERAGE_SHARE + (1 - _COVERAGE_SHARE) * used))


def matched_spans(search: str, job_title: str) -> list[tuple[int, int]]:
    """(start, end) of each word in job_title that counted towards the match, for highlighting."""
    want = [_fix_typo(w) for w in words(search)]
    return [m.span() for m in re.finditer(r"[^\W_]+", job_title)
            if norm(m.group(0)) not in _IGNORED and any(_credit(w, h) for h in words(m.group(0)) for w in want)]
