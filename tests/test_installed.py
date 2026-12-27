"""The downloaded app: starting, quitting and the files people download."""
import json
import socket
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest
import requests
from fastapi.testclient import TestClient

from jobhunter import installed
from jobhunter.app.server import create_app

ROOT = Path(__file__).parent.parent


def test_only_the_downloaded_app_can_be_quit_from_the_page(tmp_path):
    asked = []
    source = TestClient(create_app(tmp_path / "a.db"), base_url="http://127.0.0.1")
    assert source.get("/api/about").json() == {"version": "", "installed": False}
    assert source.post("/api/quit").status_code == 409
    app = TestClient(create_app(tmp_path / "b.db", version="1.0.5", quit_app=lambda: asked.append(1)), base_url="http://127.0.0.1")
    assert app.get("/api/about").json() == {"version": "1.0.5", "installed": True}
    assert app.post("/api/quit", headers={"Origin": "https://example.com"}).status_code == 403 and not asked
    assert app.post("/api/quit").json() == {"stopped": True} and asked


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBHUNTER_HOME", str(tmp_path))
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    yield tmp_path
    installed.stop(tmp_path)


def test_open_twice_then_quit(folder):
    # Two at once is what an impatient double-click does.
    command = [sys.executable, "-m", "jobhunter.installed", "--no-browser"]
    assert [p.wait(60) for p in [subprocess.Popen(command, cwd=ROOT) for _ in range(2)]] == [0, 0]
    url = installed.running(folder)
    assert requests.get(f"{url}/api/profile", timeout=5).status_code == 200
    assert installed.launch(folder, browser=False) == 0 and installed.running(folder) == url
    assert len(list((folder / "logs").glob("*.log"))) == 1, "a second server started"
    assert (folder / "data/app.db").is_file()
    assert installed.stop(folder) == 0
    assert installed.running(folder) is None and not (folder / "port").exists()


def test_a_leftover_port_file_is_not_mistaken_for_a_running_app(folder):
    with socket.socket() as other:
        other.bind(("127.0.0.1", 0))
        (folder / "port").write_text(str(other.getsockname()[1]))
        assert installed.running(folder) is None
    (folder / "port").write_text("")
    assert installed.running(folder) is None


def test_uses_the_next_port_when_one_is_taken(monkeypatch):
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        port = taken.getsockname()[1]
        monkeypatch.setattr(installed, "PORTS", range(port, port + 5))
        with installed._listen() as sock:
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
