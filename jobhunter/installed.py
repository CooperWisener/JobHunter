"""How the downloaded app starts. (From the source code, app.py starts it instead.)

It has no window of its own. Opening it starts a server in the background, if there isn't one, and shows
the page in the browser. The page has a Quit button. Personal details are kept outside the app's own
folder, so updating or removing the app leaves them alone.
"""
from __future__ import annotations

import argparse
import logging
import os
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

import requests
import uvicorn

HOST = "127.0.0.1"      # this computer only; never change this to 0.0.0.0
PORTS = range(8765, 8785)
log = logging.getLogger("jobhunter.installed")


def home() -> Path:
    if override := os.environ.get("JOBHUNTER_HOME"):        # used by the release checks
        return Path(override)
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local") / "JobHunter"
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/JobHunter"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "JobHunter"


def version() -> str:
    """Set when a release is built, and empty when running from the source code."""
    file = Path(__file__).parent / "data/version.txt"
    return file.read_text(encoding="utf-8").strip() if file.is_file() else ""


def main() -> int:
    p = argparse.ArgumentParser(prog="JobHunter")
    p.add_argument("--serve", action="store_true", help="Run the server (started by opening the app)")
    p.add_argument("--quit", action="store_true", help="Stop the server (used by the installer)")
    p.add_argument("--no-browser", action="store_true")
    args, _ = p.parse_known_args()
    folder = home()
    folder.mkdir(parents=True, exist_ok=True)
    os.chdir(folder)        # so logs land here, and the app's own folder isn't held open
    if args.serve:
        return serve(folder)
    return stop(folder) if args.quit else launch(folder, browser=not args.no_browser)


def launch(folder: Path, browser: bool = True, wait: float = 90) -> int:
    url = running(folder)
    if not url:
        _start_server(folder)
        deadline = time.monotonic() + wait
        while not (url := running(folder)):
            if time.monotonic() > deadline:
                _tell(f"JobHunter couldn't start. The newest file in this folder has the details:\n{folder / 'logs'}")
                return 1
            time.sleep(0.25)
    if browser:
        webbrowser.open(url)
    return 0


def serve(folder: Path) -> int:
    from jobhunter.app.server import create_app
    from jobhunter.runlog import setup_logging

    lock = _lock(folder)
    if lock is None:
        return 0        # opened twice in a row; the first one is still starting
    try:
        setup_logging()
        sock = _listen()
        server = uvicorn.Server(uvicorn.Config("", log_level="warning", log_config=None, timeout_graceful_shutdown=3))

        def quit_app() -> None:
            server.should_exit = True

        server.config.app = create_app(folder / "data/app.db", version=version(), quit_app=quit_app)
        (folder / "port").write_text(str(sock.getsockname()[1]), encoding="utf-8")
        log.info("JobHunter %s is running on port %s", version(), sock.getsockname()[1])
        server.run(sockets=[sock])
    except Exception:
        log.exception("JobHunter stopped because of an error")
        return 1
    finally:
        (folder / "port").unlink(missing_ok=True)
        logging.shutdown()
        lock.close()
    os._exit(0)         # don't wait for a search that's still running


def stop(folder: Path, wait: float = 15) -> int:
    if url := running(folder):
        try:
            requests.post(f"{url}/api/quit", timeout=5)
        except requests.RequestException:
            pass        # it may stop before it answers
    deadline = time.monotonic() + wait
    while (lock := _lock(folder)) is None:
        if time.monotonic() > deadline:
            return 1
        time.sleep(0.2)
    lock.close()
    return 0


def running(folder: Path) -> str | None:
    """The address of the downloaded app if it's running. Ignores a copy started from the source code."""
    try:
        url = f"http://{HOST}:{int((folder / 'port').read_text(encoding='utf-8'))}"
        with requests.Session() as s:
            s.trust_env = False     # a proxy can't reach this computer's own address
            return url if s.get(f"{url}/api/about", timeout=2).json().get("installed") is True else None
    except (OSError, ValueError, AttributeError):       # requests' errors are OSErrors
        return None


def _start_server(folder: Path) -> None:
    command = [sys.executable, "--serve"] if getattr(sys, "frozen", False) else [sys.executable, "-m", "jobhunter.installed", "--serve"]
    options = ({"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP}
               if sys.platform == "win32" else {"start_new_session": True})
    subprocess.Popen(command, cwd=folder, env=os.environ | {"PYINSTALLER_RESET_ENVIRONMENT": "1"},
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **options)


def _listen() -> socket.socket:
    for port in PORTS:
        sock = socket.socket()
        if sys.platform != "win32":     # on Windows this would let two programs share a port
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((HOST, port))
            return sock
        except OSError:
            sock.close()
    raise RuntimeError(f"Ports {PORTS[0]} to {PORTS[-1]} are all in use")


def _lock(folder: Path):
    """An open file that only one running copy can hold, or None if another has it. It's freed when that copy ends."""
    file = open(folder / "running.lock", "a+")
    try:
        file.seek(0)
        if sys.platform == "win32":
            import msvcrt
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return file
    except OSError:
        file.close()
        return None


def _tell(message: str) -> None:
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, message, "JobHunter", 0x30)
    elif sys.platform == "darwin":
        subprocess.run(["osascript", "-e", "on run argv", "-e", 'display alert "JobHunter" message (item 1 of argv)', "-e", "end run", message])
    else:
        print(message, file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
