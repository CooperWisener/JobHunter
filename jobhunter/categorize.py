"""Assign each job to the single best-matching category, or none.

Score = sum of include_keyword weights found in the TITLE (whole words), plus a
small description bonus (10% of weights found there) that only breaks near-ties.
A category whose exclude_keywords appear in the title is ruled out. A job is
kept only if its best title score >= min_score. Exact ties go to the category
whose search found the job, then to config order.
"""
from __future__ import annotations

from dataclasses import dataclass

from jobhunter.config import Category
from jobhunter.models import Job
from jobhunter.text import has_phrase, norm

DESCRIPTION_WEIGHT = 0.1


@dataclass
class Match:
    category: str | None
    score: float
    title_score: float


def score(title: str, description: str, cat: Category) -> tuple[float, float] | None:
    """(total, title_only) score, or None if an exclude keyword rules the category out."""
    t = norm(title)
    if any(has_phrase(t, kw) for kw in cat.exclude_keywords):
        return None
    title_score = sum(w for kw, w in cat.include_keywords.items() if has_phrase(t, kw))
    d = norm(description)
    desc_score = sum(w for kw, w in cat.include_keywords.items() if has_phrase(d, kw)) if d else 0
    return title_score + DESCRIPTION_WEIGHT * desc_score, title_score


def categorize(job: Job, categories: list[Category], min_score: float) -> Match:
    best: tuple | None = None
    for order, cat in enumerate(categories):
        s = score(job.title, job.description, cat)
        if s is None or s[1] < min_score:
            continue
        total, title_score = s
        # Higher score first; then prefer the category that searched for it; then config order.
        rank = (total, cat.tab == job.search_category, -order)
        if best is None or rank > best[0]:
            best = (rank, cat.tab, total, title_score)
    if best is None:
        return Match(None, 0.0, 0.0)
    _, tab, total, title_score = best
    return Match(tab, round(total, 2), title_score)
