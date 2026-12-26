"""Demonstrate the data staleness warning (task 61).

Run from the project root::

    .venv/bin/python scripts/examples/staleness_demo.py [PICTURE.png]

Works offline with made-up data and a temporary settings file; it never touches
your own data. It opens the main window on a pretend Monday, 28 December 2026,
and shows what the banner says when:

1. the newest price is from Friday (a weekend is not stale),
2. the newest price is from 18 December and the update succeeded,
3. the same, but the update failed ("Data source unavailable" keeps its own message),
4. the threshold is raised in the settings file to 14 days.

Needs a display, or ``QT_QPA_PLATFORM=offscreen``. With a file name it saves a
picture of case 2.
"""

import os
import sys
import tempfile
from datetime import date
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.refresh import RefreshResult, Status  # noqa: E402
from aexapp.settings import Settings  # noqa: E402
from aexapp.ui.main_window import MainWindow  # noqa: E402
from aexapp.watchlist import WatchlistEntry  # noqa: E402

TODAY = date(2026, 12, 28)
OK = RefreshResult(Status.OK, "Prices are up to date.")
DOWN = RefreshResult(
    Status.UNAVAILABLE, "Data source unavailable (no connection or the service is down)."
)


def play(settings: Settings, newest: date, result: RefreshResult) -> MainWindow:
    """Open a window whose newest price is ``newest``, run an update giving ``result``.

    :param settings: Where the threshold comes from.
    :param newest: Date of the newest stored price.
    :param result: What the update reports.
    :returns: The window, after the update has ended.
    """
    entries = [WatchlistEntry("ASML.AS", "ASML Holding", 700.0, 0.4, newest)]
    window = MainWindow(
        lambda: entries,
        lambda progress, cancel: result,
        stale_after_days=lambda: settings.stale_after_days,
        today=lambda: TODAY,
    )
    loop = QEventLoop()
    window.start()
    window._dialog.finished_update.connect(loop.quit)
    QTimer.singleShot(5000, loop.quit)
    loop.exec()
    window._dialog.wait()
    QApplication.processEvents()
    return window


def say(title: str, window: MainWindow) -> None:
    """Print what the banner shows."""
    shown = window.banner.text() if not window.banner.isHidden() else "(no banner)"
    print(f"{title}\n  {shown}")


def main(settings_path: Path, picture: Path | None) -> int:
    """Play the four cases.

    :param settings_path: Temporary settings file.
    :param picture: Where to save a picture of case 2, or ``None``.
    :returns: Process exit code.
    """
    app = QApplication.instance() or QApplication(sys.argv[:1])
    settings = Settings(settings_path)
    print(f"Pretend today is {TODAY} (a Monday); the threshold is {settings.stale_after_days} days")

    say("1. Newest price from Friday 25 December, update OK",
        play(settings, date(2026, 12, 25), OK))
    stale = play(settings, date(2026, 12, 18), OK)
    say("2. Newest price from 18 December, update OK", stale)
    if picture is not None:
        stale.show()
        app.processEvents()
        stale.grab().save(str(picture))
        print(f"  (picture saved to {picture})")
    say("3. Newest price from 18 December, update failed",
        play(settings, date(2026, 12, 18), DOWN))
    settings.set_stale_after_days(14)
    say(f"4. Threshold set to {Settings(settings_path).stale_after_days} days in settings.json",
        play(Settings(settings_path), date(2026, 12, 18), OK))
    return 0


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    with tempfile.TemporaryDirectory() as tmp:
        raise SystemExit(main(Path(tmp) / "settings.json", out))
