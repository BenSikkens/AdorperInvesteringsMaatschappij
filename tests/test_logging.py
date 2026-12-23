"""Tests for file logging and for what the data layers write to the log."""

import logging
import sys
from datetime import date

import pytest
from sqlalchemy.exc import OperationalError

from aexapp.datasource import SourceUnavailableError, YahooDataSource
from aexapp.logsetup import configure_logging, parse_level, shutdown_logging
from aexapp.paths import app_data_dir, default_log_path
from aexapp.repository import Instrument, PriceRepository, PriceRow, UnknownInstrumentError
from aexapp.repository.price_repository import prices_daily


@pytest.fixture(autouse=True)
def clean_logging():
    """Reset the ``aexapp`` logger and exception hook around each test."""
    hook = sys.excepthook
    yield
    shutdown_logging()
    logging.getLogger("aexapp").setLevel(logging.NOTSET)
    sys.excepthook = hook


def flush():
    """Flush every ``aexapp`` handler so the file can be read."""
    for handler in logging.getLogger("aexapp").handlers:
        handler.flush()


def test_default_log_path_is_in_appdata_on_windows(monkeypatch, tmp_path):
    """Write ``aexapp.log`` under ``%APPDATA%\\AexApp`` on Windows."""
    monkeypatch.setattr("aexapp.paths.sys.platform", "win32")
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert default_log_path() == tmp_path / "AexApp" / "aexapp.log"
    assert app_data_dir() == tmp_path / "AexApp"


def test_default_log_path_on_macos_and_linux(monkeypatch, tmp_path):
    """Write the log next to the database on macOS and Linux as well."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setattr("aexapp.paths.sys.platform", "darwin")
    assert default_log_path() == tmp_path / "Library/Application Support/AexApp/aexapp.log"
    monkeypatch.setattr("aexapp.paths.sys.platform", "linux")
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    assert default_log_path() == tmp_path / ".local/share/AexApp/aexapp.log"


def test_configure_creates_folder_and_file_and_logs(tmp_path):
    """Create the log file (and its folder) and write records to it."""
    path = configure_logging("INFO", tmp_path / "sub" / "x.log")
    logging.getLogger("aexapp.test").info("hello log")
    flush()
    text = path.read_text(encoding="utf-8")
    assert "hello log" in text and "INFO" in text and "aexapp.test" in text


@pytest.mark.parametrize(
    ("value", "expected"),
    [("debug", logging.DEBUG), ("INFO", logging.INFO), ("Warning", logging.WARNING),
     ("error", logging.ERROR), (None, logging.INFO), ("nonsense", logging.INFO),
     (logging.ERROR, logging.ERROR)],
)
def test_parse_level(value, expected):
    """Accept names in any case or numbers; fall back to INFO."""
    assert parse_level(value) == expected


def test_level_filters_records(tmp_path):
    """Drop records below the configured level."""
    path = configure_logging("WARNING", tmp_path / "x.log")
    log = logging.getLogger("aexapp.test")
    log.info("quiet")
    log.warning("loud")
    flush()
    text = path.read_text(encoding="utf-8")
    assert "loud" in text and "quiet" not in text


def test_level_from_environment(monkeypatch, tmp_path):
    """Use ``AEXAPP_LOG_LEVEL`` when no level is passed."""
    monkeypatch.setenv("AEXAPP_LOG_LEVEL", "DEBUG")
    configure_logging(None, tmp_path / "x.log")
    assert logging.getLogger("aexapp").level == logging.DEBUG


def test_configure_twice_does_not_duplicate_records(tmp_path):
    """Replace the handlers instead of adding a second set."""
    configure_logging("INFO", tmp_path / "a.log")
    path = configure_logging("INFO", tmp_path / "b.log")
    logging.getLogger("aexapp.test").info("once")
    flush()
    assert path.read_text(encoding="utf-8").count("once") == 1
    assert "once" not in (tmp_path / "a.log").read_text(encoding="utf-8")


def test_uncaught_exceptions_are_logged(tmp_path, monkeypatch):
    """Write an uncaught exception, with its traceback, to the log."""
    path = configure_logging("INFO", tmp_path / "x.log")
    monkeypatch.setattr(sys, "__excepthook__", lambda *a: None)
    try:
        raise ValueError("kaboom")
    except ValueError:
        sys.excepthook(*sys.exc_info())
    flush()
    text = path.read_text(encoding="utf-8")
    assert "CRITICAL" in text and "ValueError: kaboom" in text and "Traceback" in text


def test_data_source_errors_are_logged_with_detail(tmp_path):
    """Log the symbol, range and original library error when a fetch fails."""
    path = configure_logging("INFO", tmp_path / "x.log")

    def fail(symbol, start, end):
        raise ConnectionError("Network is unreachable")

    with pytest.raises(SourceUnavailableError):
        YahooDataSource(fail).fetch_daily("ASML.AS", date(2026, 1, 5), date(2026, 1, 9))
    flush()
    text = path.read_text(encoding="utf-8")
    assert "WARNING" in text and "ASML.AS" in text and "2026-01-05" in text
    assert "SourceUnavailableError" in text and "ConnectionError: Network is unreachable" in text


def test_repository_errors_are_logged_with_traceback(tmp_path):
    """Log the method name and traceback for an unknown instrument and for a database error."""
    path = configure_logging("INFO", tmp_path / "x.log")
    repo = PriceRepository.at_path(tmp_path / "r.db")
    repo.upsert_instruments([Instrument("A.AS", "A")])
    with pytest.raises(UnknownInstrumentError):
        repo.upsert_prices([PriceRow("NOPE.AS", date(2026, 1, 5), 1, 1, 1, 1, 1, 1)])
    prices_daily.drop(repo._engine)  # a damaged database
    with pytest.raises(OperationalError):
        repo.get_prices(["A.AS"])
    repo.close()
    flush()
    text = path.read_text(encoding="utf-8")
    assert "upsert_prices: unknown instrument(s): NOPE.AS" in text
    assert "Repository error in get_prices" in text and "Traceback" in text


def test_failed_instruments_are_logged_by_the_history_load(tmp_path):
    """Log a warning per failed instrument during a load."""
    from aexapp.history import load_history

    path = configure_logging("INFO", tmp_path / "x.log")
    repo = PriceRepository.at_path(tmp_path / "r.db")

    def fail(symbol, start, end):
        raise TimeoutError("timed out")

    load_history(YahooDataSource(fail), repo, [Instrument("ASML.AS", "ASML")], pause=0)
    flush()
    assert "ASML.AS: SourceUnavailableError" in path.read_text(encoding="utf-8")
    repo.close()
