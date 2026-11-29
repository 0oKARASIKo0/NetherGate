"""Build the one-file NetherGate Remote Panel exe and zip it for transfer."""
from __future__ import annotations

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PROGRAM = ROOT / "program"
BUILD = Path(r"C:\Users\Public\NetherGateBuild\remote")
EXE_NAME = "NetherGateRemote.exe"
ZIP_NAME = "NetherGateRemote.zip"


def make_icon() -> Path:
    target = HERE / "app.ico"
    source = PROGRAM / "i.webp"
    if not source.is_file():
        raise FileNotFoundError(source)
    image = Image.open(source).convert("RGBA")
    image.save(target, format="ICO",
               sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    return target


def main() -> None:
    icon = make_icon()
    if BUILD.exists():
        shutil.rmtree(BUILD)
    BUILD.mkdir(parents=True)

    cmd = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
        "--onefile", "--windowed",
        "--name", EXE_NAME[:-4],
        "--icon", str(icon),
        "--add-data", f"{icon}{__import__('os').pathsep}.",
        "--distpath", str(BUILD / "dist"),
        "--workpath", str(BUILD / "work"),
        "--specpath", str(BUILD),
        str(HERE / "remote_panel.py"),
    ]
    subprocess.run(cmd, check=True)

    built = BUILD / "dist" / EXE_NAME
    final_exe = HERE / EXE_NAME
    shutil.copy2(built, final_exe)

    final_zip = HERE / ZIP_NAME
    with zipfile.ZipFile(final_zip, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        zf.write(final_exe, arcname=EXE_NAME)

    print(f"built: {final_exe} ({final_exe.stat().st_size:,} bytes)")
    print(f"zipped: {final_zip} ({final_zip.stat().st_size:,} bytes)")
    with zipfile.ZipFile(final_zip) as zf:
        print(f"zip contents: {zf.namelist()}")


if __name__ == "__main__":
    main()
