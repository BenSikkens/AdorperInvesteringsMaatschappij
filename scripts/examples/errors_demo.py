"""Demonstrate plain-language error messages (task 21).

Run from the project root::

    .venv/bin/python scripts/examples/errors_demo.py

Works offline and without a display. It triggers an error that nothing in the app
catches, the way a bug would, and shows what the user sees (one short message that
names the log file) next to what the log file records (the full stack trace).
It does the same for a start-up failure. Message boxes are printed instead of
shown, so the script does not wait for a click. Uses a temporary log file.
"""

import logging
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from aexapp.logsetup import configure_logging, shutdown_logging  # noqa: E402
from aexapp.ui import error_dialog  # noqa: E402


def print_box(box: QMessageBox) -> None:
    """Print a message box instead of showing it (stands in for the user's screen).

    :param box: The box that would have been shown.
    :returns: ``0``, like a closed dialog.
    """
    print("   +-- message box " + "-" * 40)
    print(f"   | {box.text()}")
    for line in box.informativeText().splitlines():
        print(f"   | {line}")
    return 0


def main(tmp: Path) -> None:
    """Trigger the two failures and print both views.

    :param tmp: Folder for the temporary log file.
    """
    _app = QApplication(sys.argv[:1])
    QMessageBox.exec = print_box
    log_file = tmp / "aexapp.log"
    configure_logging("INFO", log_file)
    error_dialog.install_exception_hook(log_file)

    print("1. A bug that nothing catches (a division by zero inside a button handler)")
    try:
        _ = 1 / 0
    except ZeroDivisionError:
        sys.excepthook(*sys.exc_info())

    print("\n2. The app cannot start (for example the database file is locked)")
    logging.getLogger("aexapp.app").error("The app could not start", exc_info=OSError("locked"))
    error_dialog.show_error(error_dialog.CANNOT_START)

    shutdown_logging()
    print("\n3. What the log file recorded for the first failure (first lines)")
    lines = log_file.read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines) if "Unhandled error" in line)
    for line in lines[start:start + 6]:
        print("   " + line)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        main(Path(tmp))
