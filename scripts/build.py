"""Build the packaged app (PyInstaller one-folder) and test the result.

Run from the project root, on the operating system you build for (PyInstaller
cannot cross-compile)::

    python scripts/build.py

Needs ``requirements-build.txt`` installed. Writes ``dist/AexApp/``, then starts
the built program with ``--self-check`` (offscreen, no network) and fails if it
does not exit with 0. The same script runs in the GitHub Actions workflow.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def built_program() -> Path:
    """Return the path of the executable inside ``dist/AexApp``.

    :returns: ``AexApp.exe`` on Windows, ``AexApp`` elsewhere.
    """
    name = "AexApp.exe" if sys.platform == "win32" else "AexApp"
    return ROOT / "dist" / "AexApp" / name


def main() -> int:
    """Build, then self-check the built program.

    :returns: Process exit code, 0 on success.
    """
    for folder in ("build", "dist"):
        shutil.rmtree(ROOT / folder, ignore_errors=True)
    build = subprocess.run(
        [sys.executable, "-m", "PyInstaller", "--noconfirm", "packaging/aexapp.spec"],
        cwd=ROOT,
    )
    if build.returncode != 0:
        print("Build failed.")
        return build.returncode
    program = built_program()
    if not program.exists():
        print(f"Build finished but {program} is missing.")
        return 1
    seed = ROOT / "packaging" / "seed" / "prices.db"
    print("Starting database (seed): "
          + (f"included ({seed.stat().st_size / 1e6:.1f} MB)" if seed.is_file()
             else "not included; the app downloads its history on first start"))
    size = sum(f.stat().st_size for f in program.parent.rglob("*") if f.is_file())
    print(f"Built {program} ({size / 1e6:.0f} MB in {program.parent})")
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
    check = subprocess.run([str(program), "--self-check"], env=env, timeout=120)
    print(f"Self-check of the built program: exit code {check.returncode}")
    return 0 if check.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
