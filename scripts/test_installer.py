"""Try the built installer on this Windows machine: install, upgrade, uninstall.

Run from the project root, on Windows, after ``python scripts/build_installer.py``::

    python scripts/test_installer.py

Everything happens silently in a temporary folder, and the stand-in user data is
created in (and removed from) the real per-user data folder only if that folder does
not exist yet. The steps and what each must show:

1. Install: the program and the Start menu shortcut exist, and the installed program
   passes ``--self-check``.
2. Upgrade (install again over it): the stored data file is untouched, and a program file
   and shortcut with the old name (AexApp) are removed.
3. Uninstall: the program folder and the shortcut are gone, the stored data file is
   still there (a silent uninstall never removes it).

Exit code 0 means every check passed. The same script runs in the GitHub workflow.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from aexapp import __version__  # noqa: E402
from aexapp.paths import app_data_dir  # noqa: E402

FLAGS = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CURRENTUSER"]


def start_menu_shortcut() -> Path:
    """Return where the per-user Start menu shortcut is created.

    :returns: Path of ``AI-mij.lnk``.
    """
    return (Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
            / "AI-mij.lnk")


def run(command: list[str], **kwargs) -> int:
    """Run a command and return its exit code.

    :param command: The program and its arguments.
    :returns: The exit code.
    """
    return subprocess.run(command, timeout=300, **kwargs).returncode


def main() -> int:
    """Run the install, upgrade and uninstall checks.

    :returns: 0 if every check passed, 1 otherwise, 2 if this is not Windows or there is
        no installer to try.
    """
    if sys.platform != "win32":
        print("The installer can only be tried on Windows.")
        return 2
    setup = ROOT / "dist" / "installer" / f"AI-mij-Setup-{__version__}.exe"
    if not setup.is_file():
        print(f"{setup} is missing: run `python scripts/build_installer.py` first.")
        return 2
    data = app_data_dir()
    if data.exists():
        print(f"{data} already exists; this check will not touch real data. "
              "Move it away for the test, or run it on another account.")
        return 2
    failures: list[str] = []

    def check(ok: bool, what: str) -> None:
        print(f"  [{'ok' if ok else 'FAILED'}] {what}")
        if not ok:
            failures.append(what)

    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "AI-mij"
        log = Path(tmp) / "setup.log"
        options = [*FLAGS, f"/DIR={target}", f"/LOG={log}"]
        try:
            print("1. Install")
            check(run([str(setup), *options]) == 0, "setup exits with 0")
            program = target / "AI-mij.exe"
            check(program.is_file(), "AI-mij.exe is installed")
            check(start_menu_shortcut().is_file(), "Start menu shortcut exists")
            env = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
            check(run([str(program), "--self-check"], env=env) == 0,
                  "installed program passes --self-check")

            data.mkdir(parents=True)
            stored = data / "prices.db"
            stored.write_bytes(b"stand-in for stored history")
            # What an installation from before the rename left behind.
            old = [target / "AexApp.exe", start_menu_shortcut().with_name("AexApp.lnk")]
            old = [path for path in old if not path.exists()]
            for path in old:
                path.write_bytes(b"left over from AexApp")
            print("2. Upgrade (install again over the top)")
            check(run([str(setup), *options]) == 0, "setup exits with 0")
            check(program.is_file(), "AI-mij.exe is still installed")
            check(stored.read_bytes() == b"stand-in for stored history",
                  "stored data is untouched")
            check(not any(path.exists() for path in old), "old AexApp files are removed")

            print("3. Uninstall")
            uninstaller = next(target.glob("unins*.exe"), None)
            check(uninstaller is not None, "an uninstaller was installed")
            if uninstaller is not None:
                check(run([str(uninstaller), *FLAGS]) == 0, "uninstaller exits with 0")
            check(not program.exists(), "AI-mij.exe is gone")
            check(not start_menu_shortcut().exists(), "Start menu shortcut is gone")
            check(stored.is_file(), "stored data is still there")
        finally:
            shutil.rmtree(data, ignore_errors=True)
            if failures and log.is_file():
                print("--- setup log ---")
                print(log.read_text(encoding="utf-8", errors="replace")[-3000:])
    print("All checks passed." if not failures else f"{len(failures)} check(s) FAILED.")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
