"""Tests for :func:`aexapp.refresh.refresh`: offline and failure behaviour."""

import logging
import os
from datetime import UTC, date, datetime

import pytest

from aexapp.datasource import (
    DataSource,
    EmptyResultError,
    RateLimitedError,
    SourceUnavailableError,
)
from aexapp.refresh import Status, refresh
from aexapp.repository import Instrument, PriceRepository, PriceRow

INSTRUMENTS = [Instrument(s, s) for s in ("^AEX", "A.AS", "B.AS", "C.AS", "D.AS")]
NOW = datetime(2026, 12, 24, 9, 0, tzinfo=UTC)


class Source(DataSource):
    """Returns one day for each symbol unless told to raise."""

    name = "test"

    def __init__(self, errors=None):
        """Remember per-symbol errors and record which symbols were requested."""
        self.errors = errors or {}
        self.requested = []

    def fetch_daily(self, symbol, start, end):
        """Raise the symbol's error, or return a single row dated ``end``."""
        self.requested.append(symbol)
        if symbol in self.errors:
            raise self.errors[symbol]
        return [PriceRow(symbol, end, 1.0, 2.0, 0.5, 1.5, 1.5, 1)]


class Down(Source):
    """A source whose every request fails with the same error."""

    def __init__(self, error):
        """Fail every symbol with ``error``."""
        super().__init__()
        self.error = error

    def fetch_daily(self, symbol, start, end):
        """Raise the configured error."""
        self.requested.append(symbol)
        raise self.error


@pytest.fixture
def repo(tmp_path):
    """Provide an empty repository."""
    repository = PriceRepository.at_path(tmp_path / "r.db")
    yield repository
    repository.close()


def go(source, repo, end=date(2026, 12, 23), **kwargs):
    """Run :func:`refresh` with a fixed clock and no pauses."""
    return refresh(source, repo, INSTRUMENTS, end=end, pause=0, now=lambda: NOW, **kwargs)


def test_success_is_recorded(repo):
    """Report up to date and remember when the update succeeded."""
    result = go(Source(), repo)
    assert result.status is Status.OK and result.ok
    assert result.message == "Prices are up to date."
    assert result.last_update == NOW
    assert result.latest_data_date == date(2026, 12, 23)


def test_offline_keeps_stored_data_and_says_so(repo):
    """Show "Data source unavailable" with stored data date and last update date."""
    go(Source(), repo)  # an earlier successful update
    result = go(Down(SourceUnavailableError("no network")), repo, end=date(2026, 12, 30))
    assert result.status is Status.UNAVAILABLE
    assert result.message.startswith("Data source unavailable")
    assert "Showing stored data up to 2026-12-23" in result.message
    assert f"Last successful update: {NOW.astimezone().date().isoformat()}" in result.message
    assert result.last_update == NOW  # not overwritten by the failed attempt
    assert len(repo.get_prices(["^AEX"])) == 1  # stored data untouched


def test_offline_on_first_start_has_no_stored_data(repo):
    """Explain that nothing is stored yet when offline with an empty database."""
    result = go(Down(SourceUnavailableError("no network")), repo)
    assert result.status is Status.UNAVAILABLE
    assert "No prices are stored yet" in result.message
    assert result.last_update is None and result.latest_data_date is None


def test_gives_up_after_repeated_unavailable_errors(repo):
    """Stop contacting an unreachable source instead of timing out on every symbol."""
    source = Down(SourceUnavailableError("no network"))
    result = go(source, repo)
    # Four were already on their way when the third failure came in.
    assert sorted(source.requested) == ["A.AS", "B.AS", "C.AS", "^AEX"]
    assert len(result.report.failed) == 5  # the rest are reported as skipped
    assert "skipped" in result.report.failed[-1].error


def test_rate_limit_has_its_own_reason(repo):
    """Tell the user to wait when every instrument was rate limited."""
    result = go(Down(RateLimitedError("slow")), repo, rate_limit_wait=0)
    assert result.status is Status.UNAVAILABLE
    assert "too many requests" in result.message


def test_partial_failure_lists_the_instruments(repo):
    """Name the instruments that failed while the others updated."""
    result = go(Source({"B.AS": EmptyResultError("none")}), repo)
    assert result.status is Status.PARTIAL
    assert "1 of 5 instruments could not be updated (B.AS)" in result.message
    assert result.last_update is None  # not recorded: not everything updated


def test_unexpected_error_is_reported_and_logged(repo, caplog, monkeypatch):
    """Turn a crash into an ERROR result and log it, instead of raising."""

    def boom(*args, **kwargs):
        raise RuntimeError("disk full")

    monkeypatch.setattr("aexapp.refresh.update_history", boom)
    with caplog.at_level(logging.ERROR, logger="aexapp.refresh"):
        result = go(Source(), repo)
    assert result.status is Status.ERROR
    assert "RuntimeError" not in result.message and "disk full" not in result.message
    assert "Details are in the log file" in result.message
    logged = [r for r in caplog.records if "failed unexpectedly" in r.message]
    assert logged and "disk full" in "".join(
        __import__("traceback").format_exception(*logged[0].exc_info)
    )


def test_progress_callback_is_passed_through(repo):
    """Forward progress events from the update."""
    events = []
    go(Source(), repo, progress=lambda *args: events.append(args))
    assert len(events) == 2 * len(INSTRUMENTS)


def test_banner_shows_message_only_when_not_ok(repo):
    """Hide the banner when up to date and show the message otherwise."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    from aexapp.ui.status_banner import StatusBanner

    app = QApplication.instance() or QApplication([])
    banner = StatusBanner()
    banner.show_result(go(Down(SourceUnavailableError("x")), repo))
    assert not banner.isHidden()
    assert banner.text().startswith("Data source unavailable")
    banner.show_result(go(Source(), repo))
    assert banner.isHidden() and banner.text() == ""
    assert app is not None


def test_a_stopped_download_continues_where_it_stopped(repo):
    """Instruments without prices come first the next time, then the ones furthest behind."""
    source = Source()
    go(source, repo, workers=1, cancel=lambda: len(source.requested) == 2)
    repo.upsert_prices([PriceRow("^AEX", date(2026, 12, 24), 1.0, 2.0, 0.5, 1.5, 1.5, 1)])
    source.requested.clear()
    go(source, repo, end=date(2026, 12, 30), workers=1)
    assert source.requested == ["B.AS", "C.AS", "D.AS", "A.AS", "^AEX"]
