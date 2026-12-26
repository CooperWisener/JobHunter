"""Job Hunter: one command runs everything.

    python run.py                                  # all enabled categories
    python run.py --only "Salesforce Consultant"   # just these categories (repeatable)
    python run.py --dry-run                        # don't record jobs as seen
    python run.py --from-csv output/jobs.csv       # add a saved CSV to the Google Sheet, no search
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
from jobhunter.models import Job
from jobhunter.pipeline import collect, process
from jobhunter.runlog import RunStats, setup_logging
from jobhunter.sheets import JobSheet, SheetError, connect, is_configured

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
                   help="Don't update the Google Sheet or record jobs as seen")
    p.add_argument("--no-sheet", action="store_true", help="Save to CSV only, even if a Google Sheet is set up")
    p.add_argument("--from-csv", metavar="FILE",
                   help="Skip searching; add the jobs in a saved CSV to the Google Sheet")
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


def read_csv(path: str) -> list[Job]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        return [Job.from_row(r) for r in csv.DictReader(f)]


def open_sheet(args) -> JobSheet | None:
    """Connect before searching, so a setup problem shows up right away and not after 15 minutes."""
    if args.dry_run or args.no_sheet:
        return None
    if not is_configured() and not args.from_csv:
        log.info("No Google Sheet set up in .env; saving to CSV only.")
        return None
    try:
        return JobSheet(connect())
    except SheetError as e:
        raise SystemExit(f"Google Sheet: {e}\n(Use --no-sheet to run without it.)")


def update_sheet(sheet: JobSheet, jobs: list[Job], cfg, cats, stats: RunStats) -> list[Job]:
    """Returns the jobs that made it onto the sheet. Only those get recorded as seen."""
    try:
        res = sheet.sync(jobs, [c.tab for c in cats], cfg.defaults.archive_after_days)
    except Exception as e:  # the CSV is already saved, so report it and finish the run
        log.exception("Google Sheet not updated")
        stats.errors["google sheet"].append(str(e))
        return []
    stats.counters["7. added to Google Sheet"] = sum(res.added.values())
    stats.counters["8. moved to Archive"] = sum(res.archived.values())
    stats.errors["google sheet"] += res.errors
    return res.saved


def main() -> None:
    args = parse_args()
    load_dotenv()
    log_path = setup_logging()
    cfg = load_config(args.config)
    if args.from_csv and (args.dry_run or args.no_sheet):
        raise SystemExit("--from-csv adds jobs to the Google Sheet, so it can't be used with --dry-run or --no-sheet.")
    sheet = open_sheet(args)
    store = SeenStore(args.state)
    if args.from_csv:
        stats = RunStats()
        jobs = read_csv(args.from_csv)
        tabs = {j.category for j in jobs}
        store.mark(update_sheet(sheet, jobs, cfg, [c for c in cfg.categories if c.tab in tabs], stats))
        store.close()
        log.info(stats.summary())
        return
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
    if sheet:
        new = update_sheet(sheet, new, cfg, cats, stats)
    if not args.dry_run:
        store.mark(new)
    store.close()
    log.info(stats.summary())
    log.info("Log file: %s", log_path)


if __name__ == "__main__":
    main()
