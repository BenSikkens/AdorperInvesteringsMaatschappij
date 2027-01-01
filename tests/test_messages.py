"""Tests that users get plain-language messages and technical details go to the log."""

import logging
import os
import sys
import threading
from datetime import UTC, date, datetime

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from aexapp import app as app_module  # noqa: E402
from aexapp.datasource import (  # noqa: E402
    DataSource,
    EmptyResultError,
    RateLimitedError,
    SourceUnavailableError,
)
from aexapp.refresh import refresh  # noqa: E402
from aexapp.repository import Instrument, PriceRepository  # noqa: E402
from aexapp.ui import error_dialog  # noqa: E402
from aexapp.ui.error_dialog import CANNOT_START, UNEXPECTED, error_text  # noqa: E402

TECHNICAL = ("Traceback", "Error", "Exception", "yfinance", "socket", "0x", "File \"")


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


@pytest.fixture
def boxes(qapp, monkeypatch):
    """Capture message boxes instead of blocking on them; returns the captured boxes."""
    shown = []
    monkeypatch.setattr(QMessageBox, "exec", lambda self: shown.append(self) or 0)
    return shown


@pytest.fixture
def restore_hooks():
    """Put the global exception hooks back after a test."""
    main_hook, thread_hook = sys.excepthook, threading.excepthook
    yield
    sys.excepthook, threading.excepthook = main_hook, thread_hook
    error_dialog._log_path = None


class Down(DataSource):
    """A source whose every request fails with the given error."""

    name = "down"

    def __init__(self, error):
        """Store the error to raise."""
        self.error = error

    def fetch_daily(self, symbol, start, end):
        """Raise the error."""
        raise self.error


@pytest.mark.parametrize("error", [
    SourceUnavailableError("HTTPSConnectionPool(host='query1.finance.yahoo.com'): socket 0x1f"),
    RateLimitedError("429 Too Many Requests"),
    EmptyResultError("No prices for X"),
    RuntimeError("Traceback (most recent call last): File \"x.py\""),
])
def test_refresh_messages_never_contain_technical_text(tmp_path, error):
    """Every failure kind gives a message without exception names or raw error text."""
    repo = PriceRepository.at_path(tmp_path / "m.db")
    items = [Instrument("A.AS", "A")]
    result = refresh(Down(error), repo, items, end=date(2026, 12, 23), pause=0,
                     now=lambda: datetime(2026, 12, 24, tzinfo=UTC), rate_limit_wait=0)
    repo.close()
    assert result.message
    for word in TECHNICAL:
        assert word not in result.message, (word, result.message)
    assert str(error) not in result.message


def test_error_text_names_the_log_file_and_nothing_technical(tmp_path):
    """The dialog text says what to do and where the log is."""
    log_file = tmp_path / "aexapp.log"
    headline, details = error_text(UNEXPECTED, log_file)
    assert headline == UNEXPECTED
    assert str(log_file) in details and "log file" in details
    for word in TECHNICAL:
        assert word not in headline + details.replace(str(log_file), "")


def test_uncaught_error_is_logged_with_trace_and_shown_plainly(boxes, restore_hooks, caplog):
    """The trace goes to the log; the user sees one short message box."""
    error_dialog.install_exception_hook()
    try:
        raise ValueError("secret database detail")
    except ValueError:
        with caplog.at_level(logging.CRITICAL, logger="aexapp"):
            sys.excepthook(*sys.exc_info())
    record = [r for r in caplog.records if r.message == "Unhandled error"][0]
    assert record.exc_info[0] is ValueError
    assert len(boxes) == 1
    shown = boxes[0].text() + boxes[0].informativeText()
    assert "secret database detail" not in shown and "Traceback" not in shown
    assert boxes[0].text() == UNEXPECTED


def test_message_points_at_the_log_file_in_use(boxes, restore_hooks, tmp_path):
    """The hook is told which log file is in use and names exactly that one."""
    log_file = tmp_path / "custom.log"
    error_dialog.install_exception_hook(log_file)
    sys.excepthook(RuntimeError, RuntimeError("x"), None)
    assert str(log_file) in boxes[0].informativeText()


def test_errors_while_the_message_is_open_are_only_logged(boxes, restore_hooks, monkeypatch):
    """A repeating error does not stack up dialogs."""
    error_dialog.install_exception_hook()

    def reenter(self):
        boxes.append(self)
        sys.excepthook(RuntimeError, RuntimeError("again"), None)
        return 0

    monkeypatch.setattr(QMessageBox, "exec", reenter)
    sys.excepthook(RuntimeError, RuntimeError("first"), None)
    assert len(boxes) == 1


def test_error_in_a_thread_is_logged_without_a_dialog(boxes, restore_hooks, caplog):
    """Other threads must not touch widgets, so they only log."""
    error_dialog.install_exception_hook()
    with caplog.at_level(logging.CRITICAL, logger="aexapp"):
        thread = threading.Thread(target=lambda: 1 / 0, name="worker")
        thread.start()
        thread.join()
    assert any("worker" in r.getMessage() for r in caplog.records)
    assert boxes == []


def test_show_error_without_an_application_does_nothing(monkeypatch):
    """Before Qt exists there is nothing to show; the call must not fail."""
    monkeypatch.setattr(error_dialog.QApplication, "instance", staticmethod(lambda: None))
    error_dialog.show_error()


def test_start_failure_gives_a_plain_message_and_exit_code_1(
    tmp_path, boxes, restore_hooks, monkeypatch, caplog
):
    """A broken database at start ends with a message box and code 1, not a trace."""
    for name in ("XDG_DATA_HOME", "APPDATA", "HOME"):
        monkeypatch.setenv(name, str(tmp_path))
    shared = QApplication.instance() or QApplication([])
    monkeypatch.setattr("PySide6.QtWidgets.QApplication", lambda argv: shared)

    def broken(path):
        raise OSError("unable to open database file")

    monkeypatch.setattr(app_module.PriceRepository, "at_path", staticmethod(broken))
    monkeypatch.setattr(app_module, "configure_logging", lambda *a, **k: None)
    monkeypatch.setattr(app_module, "shutdown_logging", lambda: None)
    with caplog.at_level(logging.ERROR, logger="aexapp"):
        assert app_module.main([]) == 1
    assert [b.text() for b in boxes] == [CANNOT_START]
    assert "unable to open database file" not in boxes[0].informativeText()
    assert any("could not start" in r.getMessage() for r in caplog.records)
