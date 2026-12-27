"""Zip the browser extension for download:  python installer/build_extension.py 1.0.12"""
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def build(version: str, out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for file in sorted((ROOT / "extension").rglob("*")):
            if file.is_dir() or file.name.startswith("."):
                continue
            data = file.read_bytes()
            if file.name == "manifest.json":
                data = json.dumps(json.loads(data) | {"version": version}, indent=2).encode()
            z.writestr(file.relative_to(ROOT / "extension").as_posix(), data)     # manifest at the top, where browsers look
    return out


if __name__ == "__main__":
    print(build(sys.argv[1], ROOT / "dist/JobHunter-Extension.zip"))
