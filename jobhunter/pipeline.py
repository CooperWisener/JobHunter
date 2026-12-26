"""collect -> categorize -> set level -> filter -> dedupe (in-run) -> drop already-seen."""
from __future__ import annotations

import logging
from collections import Counter
from collections.abc import Callable
from datetime import date

from jobhunter.categorize import categorize
from jobhunter.config import Category, Config, Settings
from jobhunter.dedupe import SeenStore, dedupe_run, fuzzy_key
from jobhunter.filters import drop_reason
from jobhunter.levels import UNCLEAR, classify
from jobhunter.models import Job
from jobhunter.runlog import RunStats
from jobhunter.sources.ats_src import fetch_companies
from jobhunter.sources.jobspy_src import search_category

log = logging.getLogger("pipeline")


def collect(cfg: Config, cats: list[Category], stats: RunStats) -> list[Job]:
    jobs: list[Job] = []
    blocked: set[str] = set()
    for cat in cats:
        s = cfg.settings_for(cat)
        log.info("=== Searching: %s (%d terms, sites=%s, last %d days) ===",
                 cat.tab, len(cat.search_terms), s.sites, s.posted_within_days)
        jobs += search_category(cat, s, stats, blocked)
    if cfg.target_companies:
        log.info("=== Company boards: %d companies ===", len(cfg.target_companies))
        jobs += fetch_companies(cfg.target_companies, cfg.settings_for(None), stats)
    return jobs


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


def process(raw: list[Job], cfg: Config, cats: list[Category], stats: RunStats,
            store: SeenStore) -> list[Job]:
    stats.counters["1. collected"] = len(raw)
    min_score = cfg.defaults.min_category_score

    uncategorized: Counter[str] = Counter()
    dropped: Counter[str] = Counter()
    kept: list[Job] = []
    matched: list[Job] = []
    for job in raw:
        m = categorize(job, cats, min_score)
        if m.category is None:
            uncategorized[job.title] += 1
            continue
        job.category, job.match_score = m.category, m.score
        matched.append(job)

    set_levels(matched, lambda job: cfg.settings_for(job.category))
    level_drops: list[str] = []
    for job in matched:
        job.date_collected = date.today()
        reason = drop_reason(job, cfg.settings_for(m.category))
        if reason:
            # Group "title contains 'x'" etc. so the log stays short.
            dropped[reason] += 1
            if reason.startswith("level "):
                level_drops.append(f"{job.title} @ {job.company} [{job.level_basis}]")
            continue
        kept.append(job)

    stats.counters["2. no matching category"] = sum(uncategorized.values())
    stats.counters["3. dropped by filters"] = sum(dropped.values())
    deduped, n_dupes = dedupe_run(kept)
    stats.counters["4. duplicates within run"] = n_dupes
    new, n_seen = store.filter_new(deduped)
    stats.counters["5. already seen (earlier runs)"] = n_seen
    stats.counters["6. NEW jobs"] = len(new)
    for lvl, n in Counter(j.level for j in new).most_common():
        stats.counters[f"   level '{lvl}'"] = n
    for tab, n in sorted(Counter(j.category for j in new).items()):
        stats.counters[f"   new in '{tab}'"] = n

    if dropped:
        log.info("Filter drops: %s", ", ".join(f"{r} x{n}" for r, n in dropped.most_common()))
    if level_drops:
        log.info("Dropped for level: %s", "; ".join(dict.fromkeys(level_drops)))
    if uncategorized:
        sample = ", ".join(f"{t!r} x{n}" if n > 1 else repr(t) for t, n in uncategorized.most_common(20))
        log.info("Top titles with no matching category (add keywords to catch these): %s", sample)
    return sorted(new, key=lambda j: (j.category, -(j.date_posted.toordinal() if j.date_posted else 0)))
