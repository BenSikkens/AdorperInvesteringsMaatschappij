"""Demonstrate the first-run experience (task 36).

Run from the project root::

    .venv/bin/python scripts/examples/first_run_demo.py [PICTURE.png]

Works offline, with made-up prices and a temporary database; it never touches
your own data. It starts the main window the way the app does on a first start
(nothing stored) and plays out three visits:

1. The welcome screen appears; the user answers "Not now". Nothing is downloaded and
   the window says how to start later.
2. "Update now": the history downloads with a progress bar, and the user stops it
   after two instruments. The two are kept and a notice says the download stopped.
3. "Update now" again: only what is missing is downloaded and the watchlist is full.

Needs a display, or ``QT_QPA_PLATFORM=offscreen``. With a file name it also saves a
picture of the welcome screen.
"""

import os
import sys
import tempfile
from datetime import date
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.datasource import DataSource  # noqa: E402
from aexapp.refresh import refresh  # noqa: E402
from aexapp.repository import Instrument, PriceRepository, PriceRow  # noqa: E402
from aexapp.ui.main_window import MainWindow  # noqa: E402
from aexapp.ui.welcome_dialog import WelcomeDialog  # noqa: E402
from aexapp.watchlist import build_watchlist  # noqa: E402

INSTRUMENTS = [
    Instrument("^AEX", "AEX Index", "index"),
    Instrument("ASML.AS", "ASML Holding"),
    Instrument("SHELL.AS", "Shell"),
    Instrument("INGA.AS", "ING Groep"),
]


class MadeUpSource(DataSource):
    """Returns one made-up day per instrument and notes what was asked."""

    name = "made-up"

    def __init__(self) -> None:
        """Start with no requests."""
        self.requested: list[str] = []

    def fetch_daily(self, symbol, start, end):
        """Return a single row dated ``end``."""
        self.requested.append(symbol)
        return [PriceRow(symbol, end, 100.0, 102.0, 99.0, 101.0, 101.0, 1000)]


def wait_for_update(window: MainWindow) -> None:
    """Run the event loop until the window's update has ended."""
    loop = QEventLoop()
    window._dialog.finished_update.connect(loop.quit)
    QTimer.singleShot(10_000, loop.quit)
    loop.exec()
    window._dialog.wait()
    QApplication.processEvents()


def show(window: MainWindow, title: str) -> None:
    """Print what the window shows."""
    loaded = [e.symbol for e in window.model.entries() if e.as_of is not None]
    print(f"{title}")
    print(f"  rows with prices : {len(loaded)} of {window.proxy.rowCount()} {loaded}")
    print(f"  line under table : {window.as_of_label.text()}")
    print(f"  banner           : {window.banner.text() if not window.banner.isHidden() else '-'}")


def main(db_path: Path, picture: Path | None) -> int:
    """Play the three visits.

    :param db_path: SQLite file to create.
    :param picture: Where to save a picture of the welcome screen, or ``None``.
    :returns: Process exit code.
    """
    app = QApplication.instance() or QApplication(sys.argv[:1])
    repo = PriceRepository.at_path(db_path)
    repo.upsert_instruments(INSTRUMENTS)
    source = MadeUpSource()
    stop_at = {"after": 2}

    def task(progress, cancel):
        return refresh(
            source, repo, INSTRUMENTS, progress=progress, pause=0, end=date.today(),
            cancel=lambda: len(source.requested) >= stop_at["after"] or cancel(),
        )

    window = MainWindow(lambda: build_watchlist(repo), task, show_welcome=True)

    answers = iter([WelcomeDialog.Rejected])

    def answer(dialog: WelcomeDialog) -> int:
        """Stand in for the user: save a picture, then give the next answer."""
        if picture is not None:
            dialog.show()
            app.processEvents()
            dialog.grab().save(str(picture))
        reply = next(answers)
        choice = "Not now" if reply == WelcomeDialog.Rejected else "Download"
        print("Welcome screen shown; the user answers", choice)
        return reply

    WelcomeDialog.exec = answer  # no real dialog loop in a demo
    window.start()
    show(window, "1. Welcome, then 'Not now'")
    print(f"  requests so far  : {len(source.requested)}")

    window.update_button.click()  # "Update now": no welcome, the user stops it after two
    wait_for_update(window)
    show(window, "2. Download stopped after two instruments")

    stop_at["after"] = 99
    window.update_button.click()
    wait_for_update(window)
    show(window, "3. 'Update now' again")

    window.close()
    repo.close()
    ok = all(e.as_of is not None for e in window.model.entries())
    print("Result:", "all instruments loaded" if ok else "something is missing")
    return 0 if ok else 1


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    with tempfile.TemporaryDirectory() as tmp:
        raise SystemExit(main(Path(tmp) / "first_run.db", out))
