"""Try a built app the way a person would, with throwaway data and without searching any job site:

    python installer/check_app.py dist/JobHunter/JobHunter.exe 1.0.12
"""
import io
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import requests
from docx import Document


def wait_for(what, seconds: float = 90):
    deadline = time.monotonic() + seconds
    while not (got := what()):
        assert time.monotonic() < deadline, "It took too long"
        time.sleep(0.2)
    return got


def main(app: str, version: str) -> None:
    app = str(Path(app).resolve())
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        env = os.environ | {"JOBHUNTER_HOME": tmp}
        port_file, logs = Path(tmp, "data/port"), Path(tmp, "logs")

        def shown() -> int:
            """How many times the page has appeared in a window. Only the page itself can cause this."""
            return sum(f.read_text(encoding="utf-8").count("The window is showing the page") for f in logs.glob("*.log"))

        def open_app() -> subprocess.Popen:
            before, started = shown(), time.monotonic()
            process = subprocess.Popen([app], env=env)
            wait_for(lambda: shown() > before or process.poll() is not None)
            assert process.poll() is None, f"It closed with code {process.returncode}"
            print(f"window open in {time.monotonic() - started:.1f}s")
            return process

        def quit_app(process: subprocess.Popen) -> None:
            subprocess.run([app, "--quit"], env=env, check=True, timeout=60)
            assert process.wait(10) == 0
            assert not port_file.exists()

        try:
            first = open_app()
            port = port_file.read_text()
            url = f"http://127.0.0.1:{port}"
            about = requests.get(f"{url}/api/about", timeout=10).json()
            assert about == {"version": version, "can_quit": True}, about
            page = requests.get(url, timeout=10).text
            assert "<title>JobHunter" in page, page[:300]
            script = page.split('src="/assets/')[1].split('"')[0]
            assert requests.get(f"{url}/assets/{script}", timeout=10).ok
            assert "Chicago, IL" in requests.get(f"{url}/api/cities?q=chicago", timeout=10).json()

            for in_header in (False, True):
                resume = Document()
                (resume.sections[0].header if in_header else resume).add_paragraph("Sam Rivera\nsam.rivera@example.com")
                file = io.BytesIO()
                resume.save(file)
                added = requests.post(f"{url}/api/resumes?name=resume.docx", data=file.getvalue(), timeout=30).json()
                found = {"readable": added["readable"], "suggested": added["suggested"], "in_header": in_header}
                assert added["readable"] and "sam.rivera@example.com" in str(added["suggested"]), found

            subprocess.run([app], env=env, check=True, timeout=60)     # hands over to the open window, then ends
            assert first.poll() is None and port_file.read_text() == port and len(list(logs.glob("*.log"))) == 1, "Opening it twice started a second copy"
            quit_app(first)
            again = open_app()
            url = f"http://127.0.0.1:{port_file.read_text()}"
            assert len(requests.get(f"{url}/api/profile", timeout=10).json()["resumes"]) == 2, "The resumes weren't kept"
            quit_app(again)
        finally:
            subprocess.run([app, "--quit"], env=env, timeout=60)
            for log in sorted(logs.glob("*.log")):
                print(f"--- {log.name}\n{log.read_text(encoding='utf-8')}")
    print("The app works.")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
