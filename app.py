"""Open JobHunter from the source code.

    python app.py
    python app.py --no-window     # only the server, for working on the page
    python app.py --port 9000
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from jobhunter import desktop


def main() -> int:
    p = argparse.ArgumentParser(description="Open JobHunter.")
    p.add_argument("--port", type=int, help="Use this port instead of the first free one from 8765")
    p.add_argument("--no-window", action="store_true", help="Only run the server")
    args = p.parse_args()
    root = Path(__file__).resolve().parent
    if not (root / "jobhunter/app/static/index.html").is_file():
        raise SystemExit("The page hasn't been built. In the web folder, run: npm install, then npm run build")
    return desktop.run(root, ports=[args.port] if args.port else desktop.PORTS, window=not args.no_window)


if __name__ == "__main__":
    sys.exit(main())
