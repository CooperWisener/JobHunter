"""The settings for one search. The app builds them from the search form (see search.py).

To add a new filter: add a field to `Settings` and a check in filters.py.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class SearchLocation(BaseModel):
    name: str           # "City, ST"
    radius: int = 25    # miles


class SiteOverride(BaseModel):
    pause_seconds: float | None = None
    results_per_site: int | None = None


class Settings(BaseModel):
    sites: list[str] = Field(default_factory=lambda: ["indeed", "glassdoor"])
    site_overrides: dict[str, SiteOverride] = Field(default_factory=dict)
    locations: list[SearchLocation] = Field(default_factory=list)
    remote: Literal["yes", "no", "only"] = "yes"
    job_type: Literal["fulltime", "parttime", "contract", "temporary", "internship"] | None = None
    posted_within_days: int = 14
    results_per_site: int = 25
    fetch_description: bool = True      # the job level depends on it
    pause_seconds: float = 3            # between searches, to avoid being blocked
    exclude_title_keywords: list[str] = Field(default_factory=list)
    levels: list[str] = Field(default_factory=lambda: ["Entry", "Likely entry", "Unclear", "Mid", "Likely experienced", "Senior"])
    searched_title: str = ""            # "Project Manager" makes "manager" the role, not a sign of seniority
    entry_max_years: float = 2
    senior_min_years: float = 6
    min_salary: int | None = None       # per year; jobs with no listed pay are kept

    def pause_for(self, site: str) -> float:
        o = self.site_overrides.get(site)
        return o.pause_seconds if o and o.pause_seconds is not None else self.pause_seconds

    def results_for(self, site: str) -> int:
        o = self.site_overrides.get(site)
        return o.results_per_site if o and o.results_per_site is not None else self.results_per_site
