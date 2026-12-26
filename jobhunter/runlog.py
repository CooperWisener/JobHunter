"""Per-run logging: console + logs/run-YYYY-MM-DD_HHMMSS.log, plus per-site stats."""
from __future__ import annotations

import logging
from collections import defaultdict
from datetime import datetime
from pathlib import Path

LOG_DIR = Path("logs")


def setup_logging() -> Path:
    LOG_DIR.mkdir(exist_ok=True)
    path = LOG_DIR / f"run-{datetime.now():%Y-%m-%d_%H%M%S}.log"
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s", "%H:%M:%S")
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    for h in list(root.handlers):
        root.removeHandler(h)
    fh = logging.FileHandler(path, encoding="utf-8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    root.addHandler(fh)
    root.addHandler(sh)
    return path


class RunStats:
    """Counts per site: searches run, jobs found, errors."""

    def __init__(self) -> None:
        self.found: dict[str, int] = defaultdict(int)
        self.searches: dict[str, int] = defaultdict(int)
        self.errors: dict[str, list[str]] = defaultdict(list)
        self.counters: dict[str, int] = defaultdict(int)  # free-form (new, dupes, dropped...)

    def summary(self) -> str:
        lines = ["", "=== Run summary ===", f"{'site':<15}{'searches':>9}{'jobs':>7}{'errors':>8}"]
        for site in sorted(set(self.found) | set(self.searches) | set(self.errors)):
            lines.append(
                f"{site:<15}{self.searches[site]:>9}{self.found[site]:>7}{len(self.errors[site]):>8}"
            )
        for k, v in self.counters.items():
            lines.append(f"{k}: {v}")
        for site, errs in self.errors.items():
            for e in sorted(set(errs)):
                lines.append(f"  [{site}] {e}")
        return "\n".join(lines)
