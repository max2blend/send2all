"""Build standalone Windows executable Send2All-v2.0.0-Windows.exe using PyInstaller."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
ICON_PATH = ROOT / "send2all" / "web" / "assets" / "icon.ico"
WEB_DIR = ROOT / "send2all" / "web"


def main() -> None:
    exe_name = f"Send2All-v{VERSION}-Windows"
    sep = ";" if os.name == "nt" else ":"

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--name",
        exe_name,
        "--icon",
        str(ICON_PATH),
        "--add-data",
        f"{WEB_DIR}{sep}send2all/web",
        "--hidden-import",
        "tkinter",
        "--hidden-import",
        "tkinter.filedialog",
        str(ROOT / "run.py"),
    ]
    print("Running:", " ".join(cmd))
    subprocess.check_call(cmd, cwd=str(ROOT))
    out = ROOT / "dist" / f"{exe_name}.exe"
    print(f"Build complete: {out} ({out.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
