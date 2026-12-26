"""Logging to the console and to logs/run-YYYY-MM-DD_HHMMSS.log, one file each time the app starts."""
from __future__ import annotations

import logging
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
