"""One job listing, in the same shape whichever site it came from."""
from __future__ import annotations

from dataclasses import dataclass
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
    # Which search found it
    search_term: str = ""
    search_location: str = ""          # "City, ST" or "Remote"
    # Set during processing
    category: str = ""                 # the searched title it fits best
    match_score: float = 0.0
    level: str = ""                    # Entry / Likely entry / Unclear / Mid / ...
    level_basis: str = ""              # why, e.g. "Description: 2+ years"
    experience_needed: str = ""        # "3-5 years" or "Not listed"
    date_collected: date | None = None # day JobHunter found it
    job_id: str = ""                   # stable hash of the link
