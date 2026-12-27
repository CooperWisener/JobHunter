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


def main(app: str, version: str) -> None:
    app = str(Path(app).resolve())
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        env = os.environ | {"JOBHUNTER_HOME": tmp}

        def run(*args: str) -> float:
            started = time.monotonic()
            subprocess.run([app, *args], env=env, check=True, timeout=120)
            return time.monotonic() - started

        try:
            print(f"opened in {run('--no-browser'):.1f}s")
            port = Path(tmp, "port").read_text()
            url = f"http://127.0.0.1:{port}"
            about = requests.get(f"{url}/api/about", timeout=10).json()
            assert about == {"version": version, "installed": True}, about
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

            print(f"opened again in {run('--no-browser'):.1f}s")
            assert Path(tmp, "port").read_text() == port, "Opening it twice started a second copy"
            print(f"quit in {run('--quit'):.1f}s")
            assert not Path(tmp, "port").exists()
            run("--no-browser")
            assert len(requests.get(f"{url}/api/profile", timeout=10).json()["resumes"]) == 2, "The resumes weren't kept"
        finally:
            subprocess.run([app, "--quit"], env=env, timeout=60)
            for log in sorted(Path(tmp, "logs").glob("*.log")):
                print(f"--- {log.name}\n{log.read_text(encoding='utf-8')}")
    print("The app works.")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
