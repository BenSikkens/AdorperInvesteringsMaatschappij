"""Tests for the first-run experience: welcome screen, progress, cancel and retry."""

import os
import time
from datetime import UTC, date, datetime

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication, QPushButton  # noqa: E402

from aexapp.datasource import DataSource  # noqa: E402
from aexapp.history import load_history, update_history  # noqa: E402
from aexapp.refresh import Status, refresh  # noqa: E402
from aexapp.repository import Instrument, PriceRepository, PriceRow  # noqa: E402
from aexapp.ui.main_window import MainWindow  # noqa: E402
from aexapp.ui.update_dialog import UpdateProgressDialog  # noqa: E402
from aexapp.ui.welcome_dialog import WelcomeDialog  # noqa: E402
from aexapp.watchlist import build_watchlist  # noqa: E402

INSTRUMENTS = [Instrument(s, s) for s in ("^AEX", "A.AS", "B.AS", "C.AS")]
TODAY = date(2026, 12, 24)


class Source(DataSource):
    """Returns one day per symbol and records the requests."""

    name = "test"

    def __init__(self):
        """Start with no requests."""
        self.requested = []

    def fetch_daily(self, symbol, start, end):
        """Return a single row dated ``end``."""
        self.requested.append(symbol)
        return [PriceRow(symbol, end, 1.0, 2.0, 0.5, 1.5, 1.5, 1)]


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


@pytest.fixture
def repo(tmp_path):
    """Provide an empty repository that already knows the instruments."""
    repository = PriceRepository.at_path(tmp_path / "r.db")
    repository.upsert_instruments(INSTRUMENTS)
    yield repository
    repository.close()


def stop_after(n):
    """Return a cancel function that says stop once it has been asked ``n`` times."""
    asked = []

    def cancel():
        asked.append(1)
        return len(asked) > n

    return cancel


def test_cancelled_load_keeps_what_it_stored(repo):
    """Stopping a load keeps the finished instruments and marks the report."""
    source = Source()
    report = load_history(
        source, repo, INSTRUMENTS, end=TODAY, pause=0, cancel=stop_after(2)
    )
    assert report.cancelled
    assert [r.symbol for r in report.results] == ["^AEX", "A.AS"]
    assert source.requested == ["^AEX", "A.AS"]
    assert repo.get_last_date("A.AS") == TODAY
    assert repo.get_last_date("B.AS") is None


def test_load_without_cancel_is_not_cancelled(repo):
    """A load that runs to the end is not marked cancelled."""
    report = update_history(Source(), repo, INSTRUMENTS, end=TODAY, pause=0, cancel=lambda: False)
    assert not report.cancelled
    assert len(report.results) == len(INSTRUMENTS)


def test_refresh_reports_a_stop_and_does_not_count_it_as_an_update(repo):
    """A stopped refresh says so, offers a way on, and records no successful update."""
    result = refresh(
        Source(), repo, INSTRUMENTS, end=TODAY, pause=0, cancel=stop_after(1),
        now=lambda: datetime(2026, 12, 24, tzinfo=UTC),
    )
    assert result.status is Status.CANCELLED
    assert not result.ok
    assert "stopped after 1 instruments" in result.message
    assert "Update now" in result.message
    assert repo.get_last_update() is None


def test_retry_continues_where_the_stop_left_off(repo):
    """After a stop, the next update loads only the instruments that have no prices."""
    refresh(Source(), repo, INSTRUMENTS, end=TODAY, pause=0, cancel=stop_after(2))
    source = Source()
    result = refresh(source, repo, INSTRUMENTS, end=TODAY, pause=0)
    assert result.status is Status.OK
    # The two finished instruments are asked again for the overlap days only; the
    # other two get their full history.
    assert sorted(source.requested) == sorted(s.symbol for s in INSTRUMENTS)
    assert all(repo.get_last_date(s.symbol) == TODAY for s in INSTRUMENTS)


def test_dialog_cancel_button_stops_the_task(qapp):
    """The dialog's Cancel stops the task before it has worked through everything."""
    done = []

    def task(progress, cancel):
        for i, symbol in enumerate("ABCDEFGHIJ"):
            if cancel():
                break
            progress(i, 10, symbol, None)
            time.sleep(0.05)
            progress(i + 1, 10, symbol, "result")
            done.append(symbol)
        return "report"

    dialog = UpdateProgressDialog(task, initial=True)
    loop = QEventLoop()
    dialog.finished_update.connect(loop.quit)
    QTimer.singleShot(5000, loop.quit)
    QTimer.singleShot(120, dialog.findChild(QPushButton).click)  # the user presses Cancel
    dialog.start()
    loop.exec()
    dialog.wait()
    assert 1 <= len(done) < 10
    assert dialog.report == "report"
    assert dialog.windowTitle() == "Download"


def test_welcome_dialog_explains_the_app(qapp):
    """The welcome text says what the app does, and that the download can be stopped."""
    welcome = WelcomeDialog()
    text = welcome.text.text()
    assert "AEX" in text
    assert "stop the download" in text
    assert "Update now" in text


def make_window(repo, source, welcome=True):
    """Build a main window wired like the app, on ``repo`` and ``source``."""
    return MainWindow(
        load_entries=lambda: build_watchlist(repo),
        update_task=lambda progress, cancel: refresh(
            source, repo, INSTRUMENTS, progress=progress, cancel=cancel, pause=0
        ),
        show_welcome=welcome,
    )


def wait_for_update(window):
    """Spin the event loop until the window's running update has ended."""
    loop = QEventLoop()
    window._dialog.finished_update.connect(loop.quit)
    QTimer.singleShot(10_000, loop.quit)
    loop.exec()
    window._dialog.wait()
    QApplication.processEvents()


def test_first_start_welcomes_then_downloads_then_shows_the_watchlist(qapp, repo, monkeypatch):
    """With no prices stored the welcome screen comes first; accepting fills the watchlist."""
    shown = []
    monkeypatch.setattr(
        WelcomeDialog, "exec", lambda self: shown.append(1) or WelcomeDialog.Accepted
    )
    source = Source()
    window = make_window(repo, source)
    window.start()
    assert shown == [1]
    assert window._dialog.windowTitle() == "Download"
    wait_for_update(window)
    assert sorted(source.requested) == sorted(s.symbol for s in INSTRUMENTS)
    assert window.proxy.rowCount() == len(INSTRUMENTS)
    assert all(e.as_of is not None for e in window.model.entries())
    assert "Data as of" in window.as_of_label.text()
    assert window.update_button.isEnabled()
    assert window.banner.isHidden()


def test_declining_the_welcome_downloads_nothing_until_update_now(qapp, repo, monkeypatch):
    """"Not now" leaves the app empty but usable; "Update now" downloads later."""
    monkeypatch.setattr(WelcomeDialog, "exec", lambda self: WelcomeDialog.Rejected)
    source = Source()
    window = make_window(repo, source)
    window.start()
    assert source.requested == []
    assert window._dialog is None
    assert "Update now" in window.as_of_label.text()
    assert window.update_button.isEnabled()
    window.update_button.click()
    assert window._dialog.windowTitle() == "Download"
    wait_for_update(window)
    assert window.proxy.rowCount() == len(INSTRUMENTS)
    assert all(e.as_of is not None for e in window.model.entries())


def test_cancelling_the_first_download_can_be_retried(qapp, repo, monkeypatch):
    """A stop shows the loaded part and a notice; "Update now" finishes the rest."""
    monkeypatch.setattr(WelcomeDialog, "exec", lambda self: WelcomeDialog.Accepted)
    source = Source()
    stopping = {"after": 2}

    def task(progress, cancel):
        return refresh(
            source, repo, INSTRUMENTS, progress=progress, pause=0, workers=1,
            cancel=lambda: len(source.requested) >= stopping["after"] or cancel(),
        )

    window = MainWindow(lambda: build_watchlist(repo), task, show_welcome=True)
    window.start()
    wait_for_update(window)
    assert not window.banner.isHidden()
    assert "stopped" in window.banner.text()
    loaded = [e for e in window.model.entries() if e.as_of is not None]
    assert len(loaded) == 2
    assert window.update_button.isEnabled()

    stopping["after"] = 99
    window.update_button.click()
    wait_for_update(window)
    assert all(e.as_of is not None for e in window.model.entries())
    assert window.banner.isHidden()


def test_no_welcome_when_prices_are_stored(qapp, repo, monkeypatch):
    """With stored prices (a normal start or a pre-filled database) there is no welcome."""
    repo.upsert_prices([PriceRow("^AEX", TODAY, 1.0, 2.0, 0.5, 1.5, 1.5, 1)])
    monkeypatch.setattr(
        WelcomeDialog, "exec", lambda self: pytest.fail("welcome shown with data stored")
    )
    window = make_window(repo, Source())
    window.start()
    wait_for_update(window)
    assert window._dialog.windowTitle() == "Update"


def test_no_welcome_unless_asked_for(qapp, repo, monkeypatch):
    """A window built without ``show_welcome`` goes straight to the update."""
    monkeypatch.setattr(
        WelcomeDialog, "exec", lambda self: pytest.fail("welcome shown unasked")
    )
    window = make_window(repo, Source(), welcome=False)
    window.start()
    wait_for_update(window)


def test_update_now_is_hidden_without_an_update_task(qapp):
    """A window that cannot update has no "Update now" button."""
    window = MainWindow(lambda: [])
    assert window.update_button.isHidden()
