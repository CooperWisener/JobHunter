"""JobHunter's window. Opening the app starts its server and shows the page in a window; closing it stops both.

Used by the downloaded app and by app.py. The downloaded app keeps personal details outside its own folder,
so updating or removing it leaves them alone.
"""
from __future__ import annotations

import argparse
import logging
import os
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from collections.abc import Iterable
from pathlib import Path

import requests

HOST = "127.0.0.1"      # this computer only; never change this to 0.0.0.0
PORTS = range(8765, 8785)       # the browser extension looks for JobHunter on these
ICON = Path(__file__).parent / "data/icon.ico"
STARTING = """<!doctype html><title>JobHunter</title><style>
:root{color-scheme:light dark}
body{margin:0;height:100vh;display:grid;place-items:center;font:1.125rem "Segoe UI",system-ui,sans-serif;
background:light-dark(#f0f7fc,#0f1b2a);color:light-dark(#475569,#a9bacb)}</style><p role="status">Starting JobHunter</p>"""
log = logging.getLogger("jobhunter.desktop")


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
    """What the downloaded app runs."""
    p = argparse.ArgumentParser(prog="JobHunter")
    p.add_argument("--quit", action="store_true", help="Close JobHunter (used by the installer)")
    p.add_argument("--no-window", action="store_true", help="Only run the server")
    args, _ = p.parse_known_args()
    return stop(home()) if args.quit else run(home(), window=not args.no_window)


def run(folder: Path, ports: Iterable[int] = PORTS, window: bool = True) -> int:
    """Open JobHunter and wait until it's closed. If it's already open, bring that window forward instead."""
    data = folder / "data"
    data.mkdir(parents=True, exist_ok=True)
    os.chdir(folder)        # so logs land here, and the app's own folder isn't held open
    lock = _lock(folder)
    if lock is None:
        return _show_open_copy(folder)
    (data / "port").unlink(missing_ok=True)       # left behind if the computer was switched off
    from jobhunter.runlog import setup_logging
    setup_logging()
    return Desktop(folder, ports).run(window)


class Desktop:
    def __init__(self, folder: Path, ports: Iterable[int]) -> None:
        self.folder, self.ports, self.url = folder, ports, ""
        self.window = self.server = None
        self.minimized = False
        self.ready = threading.Event()        # the server has started, or couldn't
        self.thread = threading.Thread(target=self._serve, daemon=True)

    def run(self, window: bool) -> int:
        self.thread.start()
        try:
            if window and _can_show_window():
                self._show()
            else:
                self.ready.wait()
                if self.url:
                    print(f"JobHunter is running at {self.url}. Press Ctrl+C to stop.")
                    if window:
                        webbrowser.open(self.url)       # the page has a Quit button when it isn't in a window
                while self.thread.is_alive():
                    self.thread.join(0.5)
        except KeyboardInterrupt:
            pass
        if self.server:
            self.server.should_exit = True
            self.thread.join(5)
        (self.folder / "data/port").unlink(missing_ok=True)
        logging.shutdown()
        os._exit(0 if self.url else 1)         # don't wait for a search that's still running

    def _serve(self) -> None:
        try:
            import uvicorn

            from jobhunter.app.server import create_app
            sock = _listen(self.ports)
            port = sock.getsockname()[1]
            self.server = uvicorn.Server(uvicorn.Config(
                create_app(self.folder / "data/app.db", version=version(), desktop=self),
                log_level="warning", log_config=None, timeout_graceful_shutdown=3))
            self.url = f"http://{HOST}:{port}"
            (self.folder / "data/port").write_text(str(port), encoding="utf-8")
            log.info("JobHunter %s is running on port %s", version(), port)
            self.ready.set()
            self.server.run(sockets=[sock])
        except Exception:
            log.exception("JobHunter stopped because of an error")
            _tell(f"JobHunter couldn't start. The newest file in this folder has the details:\n{self.folder / 'logs'}")
        finally:
            self.ready.set()

    def _show(self) -> None:
        import webview
        webview.settings["ALLOW_DOWNLOADS"] = True
        webview.settings["ALLOW_FILE_URLS"] = False
        if sys.platform == "win32" and not getattr(sys, "frozen", False):
            import ctypes       # otherwise the taskbar shows it as Python
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("JobHunter.Source")
        w = self.window = webview.create_window("JobHunter", html=STARTING, width=1280, height=800, min_size=(420, 500))
        w.events.minimized += lambda: setattr(self, "minimized", True)
        w.events.restored += lambda: setattr(self, "minimized", False)
        w.events.maximized += lambda: setattr(self, "minimized", False)

        def load() -> None:
            self.ready.wait()
            w.events.loaded.wait(10)        # so the starting screen can't land on top of the page
            if self.url:
                w.load_url(f"{self.url}/?window")
            else:
                w.destroy()

        # Keeps the light or dark choice for next time. Nothing is shared with the person's own browser.
        webview.start(load, private_mode=False, storage_path=str(self.folder / "data/window"),
                      icon=str(ICON) if sys.platform == "win32" else None)

    # ---------- called by the server ----------

    def warn_before_closing(self, warning: str) -> None:
        """The page says what closing now would lose, if anything."""
        if self.window:
            self.window.localization["global.quitConfirmation"] = warning
            self.window.confirm_close = bool(warning)

    def bring_forward(self) -> None:
        if self.window:
            if self.minimized:
                self.window.restore()
            self.window.show()

    def quit(self) -> None:
        if self.window:
            self.window.confirm_close = False
            threading.Timer(0.2, self.window.destroy).start()       # after the page gets its answer
        else:
            self.server.should_exit = True


def _show_open_copy(folder: Path, wait: float = 60) -> int:
    deadline = time.monotonic() + wait
    while not (url := running(folder)):       # it may still be starting
        if time.monotonic() > deadline:
            return 1
        time.sleep(0.25)
    if sys.platform == "win32":
        import ctypes       # Windows only lets a program come forward if the one in front allows it
        ctypes.windll.user32.AllowSetForegroundWindow(-1)
    return 0 if _post(f"{url}/api/window/show") else 1


def stop(folder: Path, wait: float = 15) -> int:
    if not folder.is_dir():
        return 0
    if url := running(folder):
        _post(f"{url}/api/quit")
    deadline = time.monotonic() + wait
    while (lock := _lock(folder)) is None:
        if time.monotonic() > deadline:
            return 1
        time.sleep(0.2)
    lock.close()
    return 0


def running(folder: Path) -> str | None:
    """The address of the copy that uses this folder, if it's running."""
    if lock := _lock(folder):
        lock.close()
        return None
    try:
        return f"http://{HOST}:{int((folder / 'data/port').read_text(encoding='utf-8'))}"
    except (OSError, ValueError):       # it's still starting
        return None


def _post(url: str) -> bool:
    with requests.Session() as s:
        s.trust_env = False     # a proxy can't reach this computer's own address
        try:
            return s.post(url, timeout=5).ok
        except requests.RequestException:
            return False


def _can_show_window() -> bool:
    try:
        if sys.platform == "win32":
            from webview.platforms import winforms
            if not winforms.is_chromium:
                log.warning("Microsoft Edge WebView2 isn't installed, so JobHunter will open in the browser instead")
                return False
        elif sys.platform != "darwin":
            from webview.guilib import initialize
            initialize()        # fails if this Linux computer has nothing to draw a window with
        return True
    except Exception:
        log.exception("Couldn't make a window, so JobHunter will open in the browser instead")
        return False


def _listen(ports: Iterable[int]) -> socket.socket:
    for port in ports:
        sock = socket.socket()
        if sys.platform != "win32":     # on Windows this would let two programs share a port
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((HOST, port))
            return sock
        except OSError:
            sock.close()
    raise RuntimeError(f"Another program is using port {', '.join(map(str, ports))}")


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
    if not getattr(sys, "frozen", False):
        print(message, file=sys.stderr)
    elif sys.platform == "win32":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, message, "JobHunter", 0x30)
    else:
        subprocess.run(["osascript", "-e", "on run argv", "-e", 'display alert "JobHunter" message (item 1 of argv)', "-e", "end run", message])


if __name__ == "__main__":
    sys.exit(main())
