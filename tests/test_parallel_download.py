"""Tests for fetching several instruments at the same time."""

import threading
import time
from datetime import date

import pytest

from aexapp.datasource import (
    DataSource,
    RateLimitedError,
    SourceUnavailableError,
)
from aexapp.history import MAX_PARALLEL, load_history, update_history
from aexapp.refresh import Status, refresh
from aexapp.repository import Instrument, PriceRepository, PriceRow

END = date(2026, 1, 30)


def stocks(count):
    """Return made-up instruments."""
    return [Instrument(f"S{n:02}.AS", f"Stock {n}", "stock", "EUR") for n in range(count)]


class Source(DataSource):
    """A slow source that notes how many requests are in progress at once.

    :param delay: Seconds each answer takes.
    :param refuse: How often each of these symbols is refused for too many requests.
    :param factor: Multiplies every price, as a split or dividend does.
    """

    name = "slow"

    def __init__(self, delay=0.0, refuse=None, factor=1.0):
        """Start with nothing asked."""
        self.delay, self.refuse, self.factor = delay, dict(refuse or {}), factor
        self.calls, self.together = [], []
        self.busy = 0
        self.lock = threading.Lock()

    def fetch_daily(self, symbol, start, end):
        """Answer after ``delay`` with the stored days inside the range."""
        with self.lock:
            self.busy += 1
            self.together.append(self.busy)
            self.calls.append((symbol, start))
        try:
            time.sleep(self.delay)
            with self.lock:
                if self.refuse.get(symbol, 0) > 0:
                    self.refuse[symbol] -= 1
                    raise RateLimitedError("slow down")
            price = 10.0 * self.factor
            return [PriceRow(symbol, date(2026, 1, d), price, price, price, price, price, 1)
                    for d in (5, 26, 29) if start <= date(2026, 1, d) <= end]
        finally:
            with self.lock:
                self.busy -= 1


@pytest.fixture
def repo(tmp_path):
    """Provide an empty repository."""
    repository = PriceRepository.at_path(tmp_path / "p.db")
    yield repository
    repository.close()


def test_four_at_once_and_much_faster(repo):
    """Forty slow answers take about a quarter of the time of one after another."""
    source = Source(delay=0.1)
    start = time.perf_counter()
    report = update_history(source, repo, stocks(40), end=END, pause=0.025)
    assert time.perf_counter() - start < 2.5  # one at a time takes 5 seconds
    assert max(source.together) == MAX_PARALLEL == 4
    assert sorted(c[0] for c in source.calls) == [s.symbol for s in stocks(40)]
    assert [r.symbol for r in report.results] == [s.symbol for s in stocks(40)]


def test_repository_and_progress_stay_in_the_callers_thread(repo, monkeypatch):
    """Only the fetching happens elsewhere."""
    seen = set()
    upsert = repo.upsert_prices

    def note(rows):
        """Remember which thread stores."""
        seen.add(threading.current_thread())
        return upsert(rows)

    monkeypatch.setattr(repo, "upsert_prices", note)
    counts = []
    load_history(Source(), repo, stocks(9), end=END, pause=0,
                 progress=lambda done, total, symbol, result: (
                     seen.add(threading.current_thread()),
                     counts.append(done) if result else None))
    assert seen == {threading.current_thread()}
    assert counts == list(range(1, 10))


def test_restated_histories_are_reloaded_and_stored_like_one_at_a_time(tmp_path):
    """The stored prices do not depend on how many are fetched at once."""
    stored = []
    for workers in (1, 4):
        repo = PriceRepository.at_path(tmp_path / f"{workers}.db")
        load_history(Source(), repo, stocks(10), end=END, pause=0, workers=workers)
        source = Source(factor=0.5)
        report = update_history(source, repo, stocks(10), end=END, pause=0, workers=workers)
        assert len(report.restated) == 10 and len(source.calls) == 20
        stored.append(repo.get_prices([s.symbol for s in stocks(10)]))
        repo.close()
    assert stored[0] == stored[1]
    assert {row.close for row in stored[0]} == {5.0}


def test_too_many_requests_waits_and_goes_on_one_at_a_time(repo):
    """A refused instrument is tried once more, alone, after a wait."""
    source = Source(delay=0.02, refuse={"S00.AS": 1, "S01.AS": 1})
    waits = []
    report = update_history(source, repo, stocks(12), end=END, pause=0,
                            sleep=waits.append, rate_limit_wait=2.0)
    assert not report.failed and len(report.results) == 12
    assert sum(waits) >= 2.0
    assert source.together[-6:] == [1] * 6


def test_what_is_still_refused_is_named(repo):
    """After the second try the instrument counts as failed."""
    result = refresh(Source(refuse={"S02.AS": 2}), repo, stocks(6), end=END, pause=0,
                     sleep=lambda s: None)
    assert result.status is Status.PARTIAL
    assert "(S02.AS)" in result.message


def test_a_source_that_keeps_refusing_is_left_alone(repo):
    """The app does not go on asking thousands of times."""
    source = Source(refuse={s.symbol: 5 for s in stocks(50)})
    result = refresh(source, repo, stocks(50), end=END, pause=0, sleep=lambda s: None)
    assert result.status is Status.UNAVAILABLE and "too many requests" in result.message
    assert len(source.calls) <= 8
    assert len(result.report.results) == 50


def test_cancel_starts_nothing_new_and_keeps_what_came_in(repo):
    """The requests on their way finish and are stored."""
    source = Source(delay=0.05)
    report = update_history(source, repo, stocks(20), end=END, pause=0,
                            cancel=lambda: len(source.calls) >= 4)
    assert report.cancelled
    assert len(source.calls) == 4 == len(report.results)
    assert len(repo.get_prices([s.symbol for s in stocks(20)])) == 12


def test_cancel_during_the_wait_ends_it(repo):
    """The wait for too many requests can be stopped."""
    stop = threading.Event()
    report = update_history(Source(refuse={"S00.AS": 1}), repo, stocks(1), end=END, pause=0,
                            sleep=lambda s: stop.set(), cancel=stop.is_set,
                            rate_limit_wait=30)
    assert report.cancelled and report.results == ()


def test_offline_gives_up_quickly(repo):
    """Only the requests already on their way are tried."""

    class Offline(Source):
        """Every request fails."""

        def fetch_daily(self, symbol, start, end):
            """Fail as without a network."""
            self.calls.append((symbol, start))
            raise SourceUnavailableError("no network")

    source = Offline()
    result = refresh(source, repo, stocks(100), end=END, pause=0)
    assert len(source.calls) <= 6
    assert result.status is Status.UNAVAILABLE
    assert "no connection" in result.message


def test_the_app_stays_usable_during_a_download():
    """The progress bar is not modal, so the other windows keep working."""
    from PySide6.QtWidgets import QApplication

    from aexapp.ui.update_dialog import UpdateProgressDialog

    app = QApplication.instance() or QApplication([])
    dialog = UpdateProgressDialog(lambda progress, cancel: None)
    assert not dialog.isModal()
    assert app is not None
    dialog.deleteLater()
