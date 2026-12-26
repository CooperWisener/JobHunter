"""Start the JobHunter web app and open it in your browser.

    python app.py                 # http://127.0.0.1:8765
    python app.py --port 9000
    python app.py --no-browser
"""
from __future__ import annotations

import argparse
import os
import socket
import threading
import webbrowser
from pathlib import Path

import uvicorn

from jobhunter.app.server import STATIC, create_app
from jobhunter.runlog import setup_logging

HOST = "127.0.0.1"      # this computer only; never change this to 0.0.0.0


def main() -> None:
    p = argparse.ArgumentParser(description="Start the JobHunter web app.")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--no-browser", action="store_true", help="Don't open a browser window")
    args = p.parse_args()
    os.chdir(Path(__file__).resolve().parent)     # so logs and data land in this folder
    url = f"http://{HOST}:{args.port}"

    with socket.socket() as s:
        if s.connect_ex((HOST, args.port)) == 0:
            raise SystemExit(f"Something is already using {url}. If that's JobHunter, open it in your browser. "
                             f"Otherwise try: python app.py --port {args.port + 1}")
    if not (STATIC / "index.html").is_file():
        raise SystemExit("The web page hasn't been built. In the web folder, run: npm install, then npm run build")

    setup_logging()
    print(f"\nJobHunter is running at {url}\nKeep this window open while you use it. Press Ctrl+C to stop.\n")
    if not args.no_browser:
        threading.Timer(1.0, webbrowser.open, [url]).start()
    uvicorn.run(create_app(), host=HOST, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
