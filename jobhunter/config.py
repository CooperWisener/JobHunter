"""Load and validate config.yaml.

Every search setting lives in `defaults`; a category may override any of them
under `overrides:`. To add a new filter: add a field to `Settings` below and a
check in filters.py. It's automatically overridable per category.
"""
from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, field_validator

LEVELS = ["Entry", "Likely entry", "Unclear", "Mid", "Likely experienced", "Senior"]
SITES = {"indeed", "linkedin", "zip_recruiter", "glassdoor", "google"}


class SearchLocation(BaseModel):
    name: str
    radius: int = 25
    match: list[str] = Field(default_factory=list)

    @property
    def match_terms(self) -> list[str]:
        return self.match or [self.name.split(",")[0].strip()]


class SiteOverride(BaseModel):
    pause_seconds: float | None = None
    results_per_site: int | None = None


class Settings(BaseModel):
    sites: list[str] = Field(default_factory=lambda: ["indeed", "linkedin", "glassdoor"])
    site_overrides: dict[str, SiteOverride] = Field(default_factory=dict)
    locations: list[SearchLocation] = Field(default_factory=list)
    remote: Literal["yes", "no", "only"] = "yes"
    job_type: Literal["fulltime", "parttime", "contract", "temporary", "internship"] | None = "fulltime"
    posted_within_days: int = 7
    first_run_days: int | None = 14
    results_per_site: int = 25
    fetch_description: bool = True
    pause_seconds: float = 3
    exclude_title_keywords: list[str] = Field(default_factory=list)
    levels: list[str] = Field(default_factory=lambda: list(LEVELS))
    searched_title: str = ""   # web app only: "Project Manager" makes "manager" the role, not a sign of seniority
    entry_max_years: float = 2
    senior_min_years: float = 6
    max_years_experience: int | None = None
    min_salary: int | None = None      # per year; jobs with no listed pay are kept
    min_category_score: float = 4
    archive_after_days: int | None = 30
    ai_fallback: bool = False

    @field_validator("remote", mode="before")
    @classmethod
    def _yaml_bool(cls, v):
        # YAML turns bare yes/no into True/False; accept either form.
        if v is True:
            return "yes"
        if v is False:
            return "no"
        return v

    @field_validator("levels")
    @classmethod
    def _known_levels(cls, v):
        by_name = {name.lower(): name for name in LEVELS}
        bad = [x for x in v if x.strip().lower() not in by_name]
        if bad:
            raise ValueError(f"unknown level(s) {bad}; choose from {LEVELS}")
        return [by_name[x.strip().lower()] for x in v]

    @field_validator("sites")
    @classmethod
    def _known_sites(cls, v):
        bad = set(v) - SITES
        if bad:
            raise ValueError(f"unknown site(s) {sorted(bad)}; choose from {sorted(SITES)}")
        return v

    def pause_for(self, site: str) -> float:
        o = self.site_overrides.get(site)
        return o.pause_seconds if o and o.pause_seconds is not None else self.pause_seconds

    def results_for(self, site: str) -> int:
        o = self.site_overrides.get(site)
        return o.results_per_site if o and o.results_per_site is not None else self.results_per_site


class Category(BaseModel):
    tab: str
    enabled: bool = True
    search_terms: list[str]
    include_keywords: dict[str, float] = Field(default_factory=dict)
    exclude_keywords: list[str] = Field(default_factory=list)
    overrides: dict = Field(default_factory=dict)


class TargetCompany(BaseModel):
    name: str
    ats: Literal["greenhouse", "lever", "ashby"]
    slug: str


class Config(BaseModel):
    defaults: Settings
    categories: list[Category]
    target_companies: list[TargetCompany] = Field(default_factory=list)
    # Set by run.py when the history is empty; widens the date window once.
    first_run: bool = False
    # Set by `--days N`; overrides every other date window for one run.
    lookback_days: int | None = None

    def settings_for(self, cat: Category | str | None) -> Settings:
        """Global defaults + this category's overrides (+ first-run window)."""
        if isinstance(cat, str):
            cat = self.category(cat)
        merged = self.defaults.model_dump() | (cat.overrides if cat else {})
        s = Settings.model_validate(merged)
        if self.lookback_days:
            return s.model_copy(update={"posted_within_days": self.lookback_days})
        if self.first_run and s.first_run_days and s.first_run_days > s.posted_within_days:
            s = s.model_copy(update={"posted_within_days": s.first_run_days})
        return s

    def category(self, tab: str) -> Category:
        for c in self.categories:
            if c.tab == tab:
                return c
        raise KeyError(tab)

    def active_categories(self, only: list[str] | None = None) -> list[Category]:
        if only:
            wanted = {o.strip().lower() for o in only}
            known = {c.tab.lower() for c in self.categories}
            missing = wanted - known
            if missing:
                raise SystemExit(
                    f"--only: unknown category {sorted(missing)}. "
                    f"Known: {[c.tab for c in self.categories]}"
                )
            return [c for c in self.categories if c.tab.lower() in wanted]
        return [c for c in self.categories if c.enabled]


def load_config(path: str | Path = "config.yaml") -> Config:
    with open(path, encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    return Config.model_validate(raw)
