"""Show where the app's own name, AI-mij, appears.

Run from the project root::

    python scripts/examples/branding_demo.py [welcome.png]

It works offline, shows no window and touches no user data: the database is a temporary
one. It prints the window titles, the names the installer uses and what it removes of an
older AexApp installation. With a file name it also saves a picture of the welcome screen.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp import branding, paths  # noqa: E402
from aexapp.ui.main_window import MainWindow  # noqa: E402
from aexapp.ui.welcome_dialog import WelcomeDialog  # noqa: E402

ISS = Path(__file__).resolve().parents[2] / "packaging" / "installer.iss"


def main(argv: list[str]) -> int:
    """Print the names and optionally save the welcome screen.

    :param argv: Optional file name for a picture of the welcome screen.
    :returns: 0.
    """
    app = QApplication.instance() or QApplication([])
    window = MainWindow(load_entries=list, update_task=lambda progress, cancel: None)
    welcome = WelcomeDialog()
    print(f"Main window title : {window.windowTitle()}")
    print(f"Welcome heading   : Welcome to {branding.SHORT_NAME}")
    iss = ISS.read_text(encoding="utf-8")
    for name in ("AppName", "AppFullName", "AppExe", "DataFolder"):
        value = re.search(rf'^#define {name} "(.*)"', iss, re.MULTILINE).group(1)
        print(f"Installer {name:12}: {value}")
    print("Removed on upgrade:")
    for old in re.findall(r'^Type: files; Name: "(.*)"', iss, re.MULTILINE):
        print(f"  {old}")
    print(f"Data folder stays : {paths.APP_DIR_NAME} (history and settings are kept)")
    if argv:
        welcome.resize(welcome.sizeHint())
        welcome.grab().save(argv[0])
        print(f"Saved {argv[0]}")
    welcome.close()
    window.close()
    app.processEvents()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
