"""Build Send2All.exe (--onedir --noconsole) and compile Windows Setup Installer (Inno Setup 6)."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
ICON_PATH = ROOT / "send2all" / "web" / "assets" / "icon.ico"
WEB_DIR = ROOT / "send2all" / "web"
ISS_PATH = ROOT / "installer" / "Send2All.iss"


def _write_version_file(target: Path, version_str: str) -> None:
    parts = [int(x) for x in version_str.split(".")[:3]]
    while len(parts) < 4:
        parts.append(0)
    ver_tuple = tuple(parts)
    content = f"""VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={ver_tuple},
    prodvers={ver_tuple},
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable(
        '040904B0',
        [
          StringStruct('CompanyName', 'Send2All Team'),
          StringStruct('FileDescription', 'Send2All LAN Hub & PWA Server'),
          StringStruct('FileVersion', '{version_str}'),
          StringStruct('InternalName', 'Send2All'),
          StringStruct('LegalCopyright', 'Copyright (C) 2026 Send2All Team'),
          StringStruct('OriginalFilename', 'Send2All.exe'),
          StringStruct('ProductName', 'Send2All'),
          StringStruct('ProductVersion', '{version_str}')
        ]
      )
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""
    target.write_text(content, encoding="utf-8")


def _find_iscc() -> str | None:
    found = shutil.which("iscc")
    if found:
        return found
    candidates = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe",
        Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"),
        Path(r"C:\Program Files\Inno Setup 6\ISCC.exe"),
    ]
    for c in candidates:
        if c.is_file():
            return str(c)
    return None


def main() -> None:
    sep = ";" if os.name == "nt" else ":"
    build_dir = ROOT / "build"
    build_dir.mkdir(parents=True, exist_ok=True)
    ver_file = build_dir / "version_info.txt"
    _write_version_file(ver_file, VERSION)

    # 1. Build fast-startup --onedir --noconsole Send2All.exe
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--noconsole",
        "--name",
        "Send2All",
        "--icon",
        str(ICON_PATH),
        "--version-file",
        str(ver_file),
        "--add-data",
        f"{WEB_DIR}{sep}send2all/web",
        "--hidden-import",
        "tkinter",
        "--hidden-import",
        "tkinter.filedialog",
        str(ROOT / "run.py"),
    ]
    print("Building Send2All.exe (--onedir --noconsole)...")
    subprocess.check_call(cmd, cwd=str(ROOT))
    payload_dir = ROOT / "dist" / "Send2All"
    assert (payload_dir / "Send2All.exe").is_file(), "Send2All.exe not generated!"

    # 2. Compile Inno Setup Installer (with full Uninstaller, Desktop shortcut & Firewall rules)
    iscc = _find_iscc()
    if not iscc:
        raise RuntimeError("Inno Setup (ISCC.exe) not found. Please install Inno Setup 6.")

    setup_cmd = [
        iscc,
        f"/DAppVersion={VERSION}",
        f"/DPayloadDir={payload_dir}",
        f"/DOutputDirPath={ROOT / 'dist'}",
        str(ISS_PATH),
    ]
    print("Compiling Windows Setup Installer via Inno Setup...")
    subprocess.check_call(setup_cmd, cwd=str(ROOT))

    out_setup = ROOT / "dist" / f"Send2All-v{VERSION}-Setup.exe"
    print(f"Setup Installer ready: {out_setup} ({out_setup.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
