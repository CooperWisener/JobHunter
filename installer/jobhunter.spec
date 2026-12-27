# Builds the app with everything it needs, so people don't have to install Python:
#     pyinstaller --noconfirm installer/jobhunter.spec
# JOBHUNTER_VERSION sets the version, such as 1.0.12.
import os
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH).parent
VERSION = os.environ.get("JOBHUNTER_VERSION") or "0.0.0"
ICON = str(ROOT / "installer/icon.png")
Path(workpath).mkdir(parents=True, exist_ok=True)
stamp = Path(workpath, "version.txt")
stamp.write_text(VERSION, encoding="utf-8")

a = Analysis(
    [str(ROOT / "installer/start.py")],
    pathex=[str(ROOT)],
    datas=[(str(ROOT / "jobhunter/app/static"), "jobhunter/app/static"),
           (str(ROOT / "jobhunter/data"), "jobhunter/data"), (str(stamp), "jobhunter/data"),
           *collect_data_files("jobspy"), *collect_data_files("docx")],
    hiddenimports=[*collect_submodules("jobspy"), *collect_submodules("uvicorn")],
    excludes=["pytest", "tkinter", "PIL"],
)
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="JobHunter", icon=ICON, console=False, upx=False)
files = COLLECT(exe, a.binaries, a.datas, name="JobHunter", upx=False)
if sys.platform == "darwin":
    BUNDLE(files, name="JobHunter.app", icon=ICON, bundle_identifier="io.github.cooperwisener.jobhunter", version=VERSION,
           info_plist={"NSAppTransportSecurity": {"NSAllowsLocalNetworking": True}})     # the window shows a page from this computer
