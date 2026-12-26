"""Normalized job record shared by every source."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from datetime import date


@dataclass
class Job:
    title: str
    company: str
    location: str              # "City, ST" or "Remote"
    is_remote: bool
    date_posted: date | None
    source: str                # Indeed, LinkedIn, ...
    job_url: str               # job-board page
    apply_url: str             # direct company page if known, else job_url
    min_amount: float | None = None
    max_amount: float | None = None
    interval: str | None = None        # yearly / hourly / ...
    currency: str | None = None
    salary_source: str | None = None   # direct_data / description / estimated
    job_level: str | None = None       # LinkedIn only
    job_type: str | None = None
    description: str = ""
    # Where the job came from in our search (used later for categorizing + market area)
    search_category: str = ""
    search_term: str = ""
    search_location: str = ""          # config location name, or "Remote"
    # Set during processing
    category: str = ""                 # winning category (sheet tab)
    match_score: float = 0.0
    level: str = ""                    # Entry / Likely entry / Unclear / Mid / ...
    level_basis: str = ""              # why, e.g. "Description: 2+ years"
    experience_needed: str = ""        # "3-5 years" or "Not listed"
    date_collected: date | None = None # day this tool found it
    job_id: str = ""                   # stable hash, used as the hidden sheet key
    extra: dict = field(default_factory=dict)

    @classmethod
    def from_row(cls, row: dict) -> Job:
        """Rebuild a job from a saved CSV row."""
        kw = {f.name: row[f.name] for f in fields(cls) if row.get(f.name) not in (None, "")}
        for k in ("date_posted", "date_collected"):
            kw[k] = date.fromisoformat(kw[k]) if k in kw else None
        for k in ("min_amount", "max_amount", "match_score"):
            if k in kw:
                kw[k] = float(kw[k])
        kw["is_remote"] = row.get("is_remote") == "True"
        for k in ("title", "company", "location", "source", "job_url", "apply_url"):
            kw.setdefault(k, "")
        kw["description"] = row.get("description_snippet") or ""
        return cls(**kw)

    def to_row(self, description_chars: int | None = 300) -> dict:
        row = asdict(self)
        row.pop("extra")
        first = ("category", "title", "company", "location", "level", "experience_needed", "level_basis",
                 "date_posted", "date_collected")
        row = {k: row.pop(k) for k in first} | row
        desc = row.pop("description") or ""
        row["description_snippet"] = desc[:description_chars].replace("\n", " ") if description_chars else desc
        row["description_length"] = len(desc)
        return row
