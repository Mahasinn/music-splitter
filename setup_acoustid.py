"""Install fpcalc for MusicSplitter on Windows x64."""
import hashlib
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.request import urlopen
from zipfile import BadZipFile, ZipFile


ROOT = Path(__file__).resolve().parent
PACKAGE = "chromaprint-fpcalc-1.6.2-windows-x86_64"
URL = f"https://github.com/acoustid/chromaprint/releases/download/v1.6.2/{PACKAGE}.zip"
SHA256 = "b74369726676670af3ab0eadff45f960cf969fdf4a87a971ba37eaf8d530e874"


def install(binary):
    if binary.is_file():
        return
    print("Downloading fpcalc from the official Chromaprint release...")
    with tempfile.TemporaryDirectory(dir=binary.parent) as folder:
        archive = Path(folder) / "fpcalc.zip"
        with urlopen(URL, timeout=30) as response, archive.open("wb") as output:
            shutil.copyfileobj(response, output)
        with archive.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != SHA256:
                raise ValueError("ZIP checksum mismatch. Installation canceled.")
        staged = Path(folder) / "fpcalc.exe"
        with ZipFile(archive) as package:
            with package.open(f"{PACKAGE}/fpcalc.exe") as src, staged.open("wb") as dst:
                shutil.copyfileobj(src, dst)
        staged.rename(binary)


def prepare_env(root):
    try:
        with (root / ".env").open("xb") as output:
            output.write((root / ".env.example").read_bytes())
    except FileExistsError:
        pass


def main():
    if sys.platform != "win32" or platform.machine().lower() not in ("amd64", "x86_64"):
        sys.exit("This installer requires Windows x64. Install fpcalc manually and add it to PATH.")
    if sys.prefix == sys.base_prefix:
        sys.exit(r"Run .\venv\Scripts\python.exe setup_acoustid.py")
    binary = Path(sys.executable).with_name("fpcalc.exe")
    try:
        install(binary)
        subprocess.run([str(binary), "-version"], check=True, timeout=10)
        prepare_env(ROOT)
    except (OSError, ValueError, BadZipFile, subprocess.SubprocessError) as error:
        sys.exit(f"Installation failed: {error}")
    print(f"fpcalc ready at {binary}")
    print("Set ACOUSTID_API_KEY in .env to your application key, then restart the editor.")


if __name__ == "__main__":
    main()
