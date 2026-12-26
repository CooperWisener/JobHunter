"""Job Hunter: one command runs everything.

    python run.py                                  # all enabled categories
    python run.py --only "Salesforce Consultant"   # just these categories (repeatable)
    python run.py --dry-run                        # don't record jobs as seen
    python run.py --days 30                        # look back 30 days, this run only
"""
from __future__ import annotations

import argparse
import csv
import logging
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

from jobhunter.config import load_config
from jobhunter.dedupe import SeenStore
from jobhunter.pipeline import collect, process
from jobhunter.runlog import RunStats, setup_logging

log = logging.getLogger("run")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Collect job listings into a Google Sheet.")
    p.add_argument("--config", default="config.yaml")
    p.add_argument("--only", action="append", metavar="CATEGORY",
                   help="Run only this category (repeatable). Overrides `enabled:` in the config.")
    p.add_argument("--csv", help="CSV output path (default: output/jobs-YYYY-MM-DD.csv)")
    p.add_argument("--days", type=int, metavar="N",
                   help="Look back N days this run, e.g. to catch up after a gap")
    p.add_argument("--dry-run", action="store_true",
                   help="Don't record jobs as seen (so a later real run still adds them)")
    p.add_argument("--state", default="data/state.db", help=argparse.SUPPRESS)
    p.add_argument("--full-description", action="store_true",
                   help="Put the full description in the CSV instead of a 300-char snippet")
    return p.parse_args()


def default_csv() -> str:
    """output/jobs-YYYY-MM-DD.csv; adds the time if today's file exists, so no run overwrites another."""
    now = datetime.now()
    path = Path(f"output/jobs-{now:%Y-%m-%d}.csv")
    return str(path.with_name(f"jobs-{now:%Y-%m-%d_%H%M%S}.csv") if path.exists() else path)


def write_csv(jobs, path: str, full_description: bool) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    if not jobs:
        log.info("No new jobs; CSV not written.")
        return
    rows = [j.to_row(None if full_description else 300) for j in jobs]
    with open(path, "w", newline="", encoding="utf-8-sig") as f:  # -sig so Excel reads UTF-8
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    log.info("Wrote %d rows to %s", len(rows), path)


def main() -> None:
    args = parse_args()
    load_dotenv()
    log_path = setup_logging()
    cfg = load_config(args.config)
    store = SeenStore(args.state)
    cfg.first_run = store.is_empty()
    cfg.lookback_days = args.days
    if args.days:
        log.info("Looking back %s days (--days).", args.days)
    elif cfg.first_run:
        log.info("First run (no history): looking back %s days.", cfg.defaults.first_run_days)
    if args.dry_run:
        log.info("Dry run: jobs will NOT be recorded as seen.")

    cats = cfg.active_categories(args.only)
    stats = RunStats()
    raw = collect(cfg, cats, stats)
    new = process(raw, cfg, cats, stats, store)

    write_csv(new, args.csv or default_csv(), args.full_description)
    if not args.dry_run:
        store.mark(new)
    store.close()
    log.info(stats.summary())
    log.info("Log file: %s", log_path)


if __name__ == "__main__":
    main()
