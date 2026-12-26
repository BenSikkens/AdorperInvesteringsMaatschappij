"""Build the Windows installer (Inno Setup) from the PyInstaller one-folder build.

Run from the project root, on Windows, after ``python scripts/build.py``::

    python scripts/build_installer.py

Needs Inno Setup 6.3 or newer (``iscc.exe``; ``choco install innosetup``). It is found
on the PATH, through the ``ISCC`` environment variable or in the default install folders.
Writes ``dist/installer/AexApp-Setup-<version>.exe``. The version is
``aexapp.__version__``. On other systems it explains that and exits with 2, because
Inno Setup only runs on Windows.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from collections.abc import Callable, Mapping
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "packaging" / "installer.iss"
BUILT_APP = ROOT / "dist" / "AexApp"
OUTPUT_DIR = ROOT / "dist" / "installer"

#: Where Inno Setup puts itself, tried when it is not on the PATH.
DEFAULT_FOLDERS = (
    "%ProgramFiles(x86)%/Inno Setup 6",
    "%ProgramFiles%/Inno Setup 6",
    "%LOCALAPPDATA%/Programs/Inno Setup 6",
)


def find_iscc(
    env: Mapping[str, str] | None = None,
    which: Callable[[str], str | None] = shutil.which,
    exists: Callable[[Path], bool] = Path.is_file,
) -> Path | None:
    """Find the Inno Setup command line compiler.

    :param env: Environment variables (default: the real ones).
    :param which: PATH lookup, replaceable in tests.
    :param exists: File check, replaceable in tests.
    :returns: Path of ``ISCC.exe``, or ``None`` if it cannot be found.
    """
    env = os.environ if env is None else env
    explicit = env.get("ISCC")
    if explicit and exists(Path(explicit)):
        return Path(explicit)
    found = which("iscc")
    if found:
        return Path(found)
    for folder in DEFAULT_FOLDERS:
        for name, value in env.items():
            folder = folder.replace(f"%{name}%", value)
        candidate = Path(folder) / "ISCC.exe"
        if "%" not in folder and exists(candidate):
            return candidate
    return None


def installer_command(iscc: Path, version: str) -> list[str]:
    """Return the compiler command line.

    :param iscc: Path of ``ISCC.exe``.
    :param version: Program version to put in the installer, for example ``"0.1.0"``.
    :returns: The argument list.
    """
    return [str(iscc), f"/DAppVersion={version}", str(SCRIPT)]


def main() -> int:
    """Compile the installer.

    :returns: Process exit code: 0 on success, 2 if this system or setup cannot build it.
    """
    if sys.platform != "win32":
        print("The installer can only be built on Windows (Inno Setup is a Windows program).\n"
              "Use the 'build' workflow on GitHub, or a Windows PC; see docs/building.md.")
        return 2
    if not (BUILT_APP / "AexApp.exe").is_file():
        print(f"{BUILT_APP} is missing: run `python scripts/build.py` first.")
        return 2
    iscc = find_iscc()
    if iscc is None:
        print("Inno Setup (ISCC.exe) was not found. Install it (`choco install innosetup`) "
              "or set the ISCC environment variable to its path.")
        return 2
    sys.path.insert(0, str(ROOT / "src"))
    from aexapp import __version__

    result = subprocess.run(installer_command(iscc, __version__), cwd=ROOT)
    if result.returncode != 0:
        print("Inno Setup failed.")
        return result.returncode
    setup = OUTPUT_DIR / f"AexApp-Setup-{__version__}.exe"
    print(f"Built {setup} ({setup.stat().st_size / 1e6:.0f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
