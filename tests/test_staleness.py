"""Tests for the data staleness warning."""

import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.refresh import RefreshResult, Status  # noqa: E402
from aexapp.settings import Settings  # noqa: E402
from aexapp.staleness import DEFAULT_STALE_AFTER_DAYS, staleness_message  # noqa: E402
from aexapp.ui.main_window import MainWindow  # noqa: E402
from aexapp.watchlist import WatchlistEntry  # noqa: E402

TODAY = date(2026, 12, 28)  # a Monday


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def entries_as_of(day):
    """Return one watchlist entry whose newest price is from ``day``."""
    return lambda: [WatchlistEntry("A.AS", "Alpha", 5.0, 1.0, day)]


def test_recent_data_gets_no_warning():
    """A weekend is not stale: Friday's close on Monday is fine, as is exactly the limit."""
    assert staleness_message(date(2026, 12, 25), TODAY, 3) is None
    assert staleness_message(TODAY, TODAY, 3) is None


def test_old_data_names_the_date_and_the_connection():
    """Past the limit the message names the date, the age and suggests the connection."""
    text = staleness_message(date(2026, 12, 24), TODAY, 3)
    assert text.startswith("Prices may be out of date")
    assert "2026-12-24" in text
    assert "4 days ago" in text
    assert "internet connection" in text


def test_the_warning_is_not_the_unavailable_message():
    """The wording differs from a failed update's, which starts "Data source unavailable"."""
    assert "unavailable" not in staleness_message(date(2026, 1, 1), TODAY, 3)


def test_nothing_stored_is_not_stale():
    """With no prices at all there is nothing to call old."""
    assert staleness_message(None, TODAY, 3) is None


def test_threshold_is_respected():
    """A larger limit silences the warning; zero warns about anything but today."""
    day = date(2026, 12, 20)
    assert staleness_message(day, TODAY, 10) is None
    assert staleness_message(TODAY - timedelta(days=1), TODAY, 0) is not None


def test_threshold_setting_default_saved_and_damaged(tmp_path):
    """The threshold defaults to 3, is saved, and a bad value falls back to the default."""
    path = tmp_path / "settings.json"
    settings = Settings(path)
    assert settings.stale_after_days == DEFAULT_STALE_AFTER_DAYS == 3
    assert settings.set_stale_after_days(7)
    assert Settings(path).stale_after_days == 7
    for bad in ("soon", -2, True, 2.5, None):
        settings.set("stale_after_days", bad)
        assert settings.stale_after_days == 3


def test_window_warns_when_no_update_runs_and_data_is_old(qapp):
    """Without an update task the stored data is judged as it is."""
    window = MainWindow(entries_as_of(date(2026, 12, 20)), today=lambda: TODAY)
    window.start()
    assert not window.banner.isHidden()
    assert "2026-12-20" in window.banner.text()


def test_window_is_quiet_for_recent_data(qapp):
    """Recent data leaves the banner hidden."""
    window = MainWindow(entries_as_of(date(2026, 12, 25)), today=lambda: TODAY)
    window.start()
    assert window.banner.isHidden()


def test_window_uses_the_configured_threshold(qapp):
    """The window asks for the threshold each time, so a changed setting applies."""
    limit = {"days": 30}
    window = MainWindow(
        entries_as_of(date(2026, 12, 1)),
        today=lambda: TODAY,
        stale_after_days=lambda: limit["days"],
    )
    window.start()
    assert window.banner.isHidden()
    limit["days"] = 3
    window.show_staleness()
    assert not window.banner.isHidden()


def run_update(window):
    """Start the window and spin the event loop until its update has ended."""
    loop = QEventLoop()
    window.start()
    window._dialog.finished_update.connect(loop.quit)
    QTimer.singleShot(5000, loop.quit)
    loop.exec()
    window._dialog.wait()
    QApplication.processEvents()


def test_successful_update_with_old_data_still_warns(qapp):
    """The source is reachable (OK) but has nothing newer: the warning shows."""
    ok = RefreshResult(Status.OK, "Prices are up to date.")
    window = MainWindow(
        entries_as_of(date(2026, 12, 18)), lambda progress, cancel: ok, today=lambda: TODAY
    )
    run_update(window)
    assert not window.banner.isHidden()
    assert window.banner.text().startswith("Prices may be out of date")


def test_a_failed_update_keeps_its_own_message(qapp):
    """"Data source unavailable" is not replaced by the staleness warning."""
    down = RefreshResult(Status.UNAVAILABLE, "Data source unavailable (test).")
    window = MainWindow(
        entries_as_of(date(2026, 12, 18)), lambda progress, cancel: down, today=lambda: TODAY
    )
    run_update(window)
    assert window.banner.text() == "Data source unavailable (test)."
