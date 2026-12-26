"""Demonstrate the update progress dialog (task 10).

Run from the project root::

    .venv/bin/python scripts/examples/update_dialog_demo.py

Opens a small window with a progress bar while three instruments update in a
background thread. A clock in the window keeps ticking to show that the UI
stays responsive. Needs a display and an internet connection. To run without
a display (the bar is then invisible, only the console output is shown), set
``QT_QPA_PLATFORM=offscreen``.
"""

import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from aexapp.datasource import YahooDataSource
from aexapp.history import format_report, update_history
from aexapp.repository import Instrument, PriceRepository
from aexapp.ui.update_dialog import UpdateProgressDialog

INSTRUMENTS = [
    Instrument("^AEX", "AEX Index", "index"),
    Instrument("ASML.AS", "ASML Holding"),
    Instrument("SHELL.AS", "Shell"),
]


def main(db_path: Path) -> int:
    """Run an update in the dialog and print the result.

    :param db_path: SQLite file to create (an existing file is reused).
    :returns: Process exit code.
    """
    app = QApplication(sys.argv)
    repo = PriceRepository.at_path(db_path)
    source = YahooDataSource()

    def task(progress, cancel):
        return update_history(source, repo, INSTRUMENTS, progress=progress, pause=1.0)

    dialog = UpdateProgressDialog(task)
    ticks = []
    clock = QTimer()
    clock.timeout.connect(lambda: ticks.append(1))
    clock.start(100)

    def done():
        clock.stop()
        app.quit()

    dialog.finished_update.connect(done)
    dialog.start()
    app.exec()
    dialog.wait()

    print(f"UI thread handled {len(ticks)} clock ticks (100 ms each) during the update")
    if dialog.error:
        print("Update crashed:", dialog.error)
        return 1
    print(format_report(dialog.report))
    repo.close()
    return 0


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        raise SystemExit(main(Path(tmp) / "dialog.db"))
