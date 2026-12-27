"""Opening and closing the app, and the files people download."""
import json
import socket
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import pytest
import requests
from fastapi.testclient import TestClient

from jobhunter import desktop
from jobhunter.app.server import create_app

ROOT = Path(__file__).parent.parent


class FakeDesktop:
    def __init__(self):
        self.asked = []

    def quit(self): self.asked.append("quit")
    def bring_forward(self): self.asked.append("show")
    def warn_before_closing(self, warning): self.asked.append(warning)


def test_the_page_can_quit_and_say_what_closing_would_lose(tmp_path):
    desktop = FakeDesktop()
    app = TestClient(create_app(tmp_path / "b.db", version="1.0.5", desktop=desktop), base_url="http://127.0.0.1")
    assert app.get("/api/about").json() == {"version": "1.0.5", "can_quit": True}
    for method, path in (("POST", "/api/quit"), ("POST", "/api/window/show"), ("PUT", "/api/window")):
        assert app.request(method, path, headers={"Origin": "https://example.com"}).status_code == 403
        assert app.request(method, path, headers={"Origin": "moz-extension://abc", "X-JobHunter-Extension": "1"}).status_code == 403
    assert not desktop.asked
    app.put("/api/window", json={"warning": "A search is running."})
    app.post("/api/window/show")
    assert app.post("/api/quit").json() == {"stopped": True}
    assert desktop.asked == ["A search is running.", "show", "quit"]


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBHUNTER_HOME", str(tmp_path))
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    yield tmp_path
    desktop.stop(tmp_path)


def test_open_twice_then_quit(folder):
    # Two at once is what an impatient double-click does. One runs, and the other hands over to it.
    command = [sys.executable, "-m", "jobhunter.desktop", "--no-window"]
    both = [subprocess.Popen(command, cwd=ROOT) for _ in range(2)]
    deadline = time.monotonic() + 60
    while all(p.poll() is None for p in both) and time.monotonic() < deadline:
        time.sleep(0.1)
    assert sorted(str(p.poll()) for p in both) == ["0", "None"]
    url = desktop.running(folder)
    assert requests.get(f"{url}/api/profile", timeout=5).status_code == 200
    assert subprocess.run(command, cwd=ROOT, timeout=60).returncode == 0 and desktop.running(folder) == url
    assert len(list((folder / "logs").glob("*.log"))) == 1, "a second server started"
    assert (folder / "data/app.db").is_file()
    assert desktop.stop(folder) == 0
    assert [p.wait(10) for p in both] == [0, 0]
    assert desktop.running(folder) is None and not (folder / "data/port").exists()


def test_a_leftover_port_file_is_not_mistaken_for_a_running_app(folder):
    (folder / "data").mkdir()
    (folder / "data/port").write_text("8765")
    assert desktop.running(folder) is None
    assert desktop.stop(folder) == 0


def test_uses_the_next_port_when_one_is_taken():
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        port = taken.getsockname()[1]
        with desktop._listen(range(port, port + 5)) as sock:
            assert port < sock.getsockname()[1] < port + 5


def test_extension_download(tmp_path):
    sys.path.insert(0, str(ROOT / "installer"))
    try:
        from build_extension import build
    finally:
        sys.path.pop(0)
    with zipfile.ZipFile(build("1.0.5", tmp_path / "x.zip")) as z:
        manifest = json.loads(z.read("manifest.json"))
        assert manifest["version"] == "1.0.5" and manifest["name"] == "JobHunter"
        here = {f.relative_to(ROOT / "extension").as_posix() for f in (ROOT / "extension").rglob("*") if f.is_file()}
        assert set(z.namelist()) == here
