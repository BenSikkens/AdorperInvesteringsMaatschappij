"""Tests for the initial history load, using a fake data source (no network)."""

from datetime import date, timedelta

import pytest

from aexapp.datasource import (
    DataSource,
    EmptyResultError,
    RateLimitedError,
    SourceUnavailableError,
)
from aexapp.history import (
    EARLIEST_DATE,
    OVERLAP_DAYS,
    InstrumentResult,
    format_report,
    load_history,
    main,
    update_history,
)
from aexapp.repository import Instrument, PriceRepository, PriceRow

INSTRUMENTS = [
    Instrument("^AEX", "AEX Index", "index"),
    Instrument("ASML.AS", "ASML Holding"),
    Instrument("SHELL.AS", "Shell"),
]


class FakeSource(DataSource):
    """A data source returning canned rows, or raising canned errors per symbol."""

    name = "fake"

    def __init__(self, errors=None):
        """Remember which symbols should fail and start recording calls."""
        self.errors = errors or {}
        self.calls = []

    def fetch_daily(self, symbol, start, end):
        """Record the call, then raise the symbol's error or return three days."""
        self.calls.append((symbol, start, end))
        if symbol in self.errors:
            raise self.errors[symbol]
        return [
            PriceRow(symbol, date(2026, 1, d), 1.0, 2.0, 0.5, 1.5, 1.5, 10) for d in (5, 6, 7)
        ]


@pytest.fixture
def repo(tmp_path):
    """Provide an empty repository on a temporary file."""
    repository = PriceRepository.at_path(tmp_path / "h.db")
    yield repository
    repository.close()


def run(source, repo, **kwargs):
    """Call :func:`load_history` without real pauses."""
    kwargs.setdefault("sleep", lambda s: None)
    return load_history(source, repo, INSTRUMENTS, **kwargs)


def test_fetches_each_instrument_once_for_full_history(repo):
    """Make exactly one request per instrument, from the earliest date to today."""
    source = FakeSource()
    run(source, repo, end=date(2026, 2, 1))
    assert source.calls == [(i.symbol, EARLIEST_DATE, date(2026, 2, 1)) for i in INSTRUMENTS]


def test_end_defaults_to_today(repo):
    """Use today as the end date when none is given."""
    source = FakeSource()
    run(source, repo)
    assert {call[2] for call in source.calls} == {date.today()}


def test_stores_instruments_and_prices_through_the_repository(repo):
    """Persist the instruments and all their rows."""
    report = run(FakeSource(), repo)
    assert {i.symbol for i in repo.get_instruments()} == {i.symbol for i in INSTRUMENTS}
    for instrument in INSTRUMENTS:
        assert len(repo.get_prices([instrument.symbol])) == 3
    assert report.total_rows == 9
    assert not report.failed


def test_progress_is_reported_per_instrument(repo):
    """Call the callback before and after every instrument with running counts."""
    events = []
    run(FakeSource(), repo, workers=1, progress=lambda *args: events.append(args))
    assert [(d, t, s, r is None) for d, t, s, r in events] == [
        (0, 3, "^AEX", True),
        (1, 3, "^AEX", False),
        (1, 3, "ASML.AS", True),
        (2, 3, "ASML.AS", False),
        (2, 3, "SHELL.AS", True),
        (3, 3, "SHELL.AS", False),
    ]
    assert events[1][3] == InstrumentResult("^AEX", rows=3, new_rows=3)


def test_a_failure_does_not_stop_the_others(repo):
    """Keep loading after one instrument fails and list the failure."""
    source = FakeSource({"ASML.AS": RateLimitedError("slow down")})
    report = run(source, repo, workers=1, rate_limit_wait=0)
    # The refused one is tried once more.
    assert [c[0] for c in source.calls] == ["^AEX", "ASML.AS", "ASML.AS", "SHELL.AS"]
    assert [r.symbol for r in report.succeeded] == ["^AEX", "SHELL.AS"]
    assert [r.symbol for r in report.failed] == ["ASML.AS"]
    assert report.failed[0].error == "RateLimitedError: slow down"
    assert repo.get_prices(["ASML.AS"]) == []
    assert len(repo.get_prices(["SHELL.AS"])) == 3


def test_all_failure_kinds_are_collected(repo):
    """Collect every failure, whatever its type, in load order."""
    source = FakeSource(
        {"^AEX": EmptyResultError("none"), "SHELL.AS": SourceUnavailableError("down")}
    )
    report = run(source, repo)
    assert [(r.symbol, r.error.split(":")[0]) for r in report.failed] == [
        ("^AEX", "EmptyResultError"),
        ("SHELL.AS", "SourceUnavailableError"),
    ]


def test_pause_between_requests_but_not_before_the_first(repo):
    """Wait between instruments only."""
    waits = []
    run(FakeSource(), repo, pause=0.5, sleep=waits.append)
    assert waits == [0.5, 0.5]


def test_running_again_creates_no_duplicates(repo):
    """Load twice and still hold one row per day."""
    run(FakeSource(), repo)
    run(FakeSource(), repo)
    assert len(repo.get_prices(["ASML.AS"])) == 3


def test_format_report_lists_failures(repo):
    """Show counts and each failed symbol with its reason."""
    report = run(FakeSource({"ASML.AS": EmptyResultError("none")}), repo)
    text = format_report(report)
    assert "Loaded 2 of 3 instruments, 6 daily rows (6 new)." in text
    assert "1 failed:" in text
    assert "ASML.AS: EmptyResultError: none" in text


def test_main_returns_exit_code(monkeypatch, tmp_path, capsys):
    """Return 1 and print progress when an instrument fails."""
    csv = tmp_path / "i.csv"
    csv.write_text(
        "symbol,name,type,currency\nASML.AS,ASML,stock,EUR\nBAD.AS,Bad,stock,EUR\n",
        encoding="utf-8",
    )
    fake = FakeSource({"BAD.AS": EmptyResultError("none")})
    monkeypatch.setattr("aexapp.history.YahooDataSource", lambda: fake)
    code = main(["--db", str(tmp_path / "m.db"), "--instruments", str(csv)])
    out = capsys.readouterr().out
    assert code == 1
    assert "ASML.AS ... 3 days" in out
    assert "BAD.AS ... FAILED" in out
    assert "Loaded 1 of 2" in out


class DatedSource(DataSource):
    """A source holding a fixed set of days per symbol, honouring the date range."""

    name = "dated"

    def __init__(self, days):
        """Store the available days (a list of ``date``) and start recording calls."""
        self.days = days
        self.calls = []

    def fetch_daily(self, symbol, start, end):
        """Return the stored days inside ``[start, end]``, or raise if there are none."""
        self.calls.append((symbol, start, end))
        rows = [
            PriceRow(symbol, d, 1.0, 2.0, 0.5, 1.5, 1.5, 10)
            for d in self.days
            if start <= d <= end
        ]
        if not rows:
            raise EmptyResultError("no prices")
        return rows


def days(*numbers):
    """Return January 2026 dates for the given day numbers."""
    return [date(2026, 1, n) for n in numbers]


def test_update_fetches_only_missing_days(repo):
    """Start the request at the last stored day instead of the earliest date."""
    run(DatedSource(days(5, 6, 7)), repo, end=date(2026, 1, 7))
    source = DatedSource(days(5, 6, 7, 8, 9))
    report = update_history(source, repo, INSTRUMENTS, end=date(2026, 1, 9), sleep=lambda s: None)
    assert {call[1] for call in source.calls} == {date(2026, 1, 7) - timedelta(days=OVERLAP_DAYS)}
    assert [r.new_rows for r in report.results] == [2, 2, 2]
    assert len(repo.get_prices(["ASML.AS"])) == 5


def test_update_twice_changes_nothing_the_second_time(repo):
    """Report no new days and keep the stored rows identical on a repeat update."""
    kwargs = {"end": date(2026, 1, 9), "sleep": lambda s: None}
    update_history(DatedSource(days(5, 6, 7, 8, 9)), repo, INSTRUMENTS, **kwargs)
    before = repo.get_prices(["^AEX", "ASML.AS", "SHELL.AS"])
    report = update_history(DatedSource(days(5, 6, 7, 8, 9)), repo, INSTRUMENTS, **kwargs)
    assert report.total_new_rows == 0
    assert not report.failed
    assert repo.get_prices(["^AEX", "ASML.AS", "SHELL.AS"]) == before


def test_update_without_stored_data_loads_full_history(repo):
    """Ask for the earliest date when an instrument has nothing stored."""
    source = DatedSource(days(5, 6))
    report = update_history(source, repo, INSTRUMENTS, end=date(2026, 1, 9), sleep=lambda s: None)
    assert {call[1] for call in source.calls} == {EARLIEST_DATE}
    assert report.total_new_rows == 6


def test_update_refreshes_the_last_stored_day(repo):
    """Replace the latest stored day, which may have been an unfinished day."""
    repo.upsert_instruments(INSTRUMENTS)
    repo.upsert_prices([PriceRow("^AEX", date(2026, 1, 7), 1.0, 2.0, 0.5, 1.2, 1.2, 0)])
    update_history(
        DatedSource(days(7)), repo, INSTRUMENTS[:1], end=date(2026, 1, 9), sleep=lambda s: None
    )
    assert repo.get_prices(["^AEX"])[0].close == 1.5


def test_update_treats_empty_answer_as_up_to_date(repo):
    """Do not report a failure when the source has nothing newer."""
    run(DatedSource(days(5)), repo, end=date(2026, 1, 5))

    class Nothing(DatedSource):
        def fetch_daily(self, symbol, start, end):
            raise EmptyResultError("nothing")

    report = update_history(
        Nothing([]), repo, INSTRUMENTS, end=date(2026, 1, 9), sleep=lambda s: None
    )
    assert not report.failed
    assert report.total_new_rows == 0


def test_update_skips_request_when_last_day_is_after_end(repo):
    """Make no request when the stored data already goes past the end date."""
    run(DatedSource(days(5, 6)), repo, end=date(2026, 1, 6))
    source = DatedSource(days(5, 6))
    update_history(source, repo, INSTRUMENTS, end=date(2026, 1, 5), sleep=lambda s: None)
    assert source.calls == []


def test_update_failure_does_not_stop_others(repo):
    """Record a failing instrument and still update the rest."""
    run(DatedSource(days(5)), repo, end=date(2026, 1, 5))
    source = FakeSource({"ASML.AS": SourceUnavailableError("down")})
    report = update_history(source, repo, INSTRUMENTS, end=date(2026, 1, 9), sleep=lambda s: None)
    assert [r.symbol for r in report.failed] == ["ASML.AS"]
    assert len(report.succeeded) == 2


def test_give_up_after_repeated_unavailable_errors(repo):
    """Skip the remaining instruments after N unavailable errors in a row."""
    source = FakeSource({i.symbol: SourceUnavailableError("down") for i in INSTRUMENTS})
    report = update_history(
        source, repo, INSTRUMENTS, give_up_after=2, end=date(2026, 1, 9), sleep=lambda s: None,
        workers=1,
    )
    assert [c[0] for c in source.calls] == ["^AEX", "ASML.AS"]
    assert [r.symbol for r in report.failed] == ["^AEX", "ASML.AS", "SHELL.AS"]
    assert report.failed[-1].error_type == "SourceUnavailableError"
    assert "skipped" in report.failed[-1].error


def test_give_up_counts_only_consecutive_unavailable_errors(repo):
    """Reset the count after a success or a different kind of failure."""
    source = FakeSource(
        {"^AEX": SourceUnavailableError("down"), "ASML.AS": EmptyResultError("none")}
    )
    update_history(
        source, repo, INSTRUMENTS, give_up_after=2, end=date(2026, 1, 9), sleep=lambda s: None
    )
    assert [c[0] for c in source.calls] == ["^AEX", "ASML.AS", "SHELL.AS"]


class RestatingSource(DatedSource):
    """A source whose prices all scale by ``factor``, like Yahoo after a split or dividend."""

    name = "restating"

    def __init__(self, days, factor=1.0):
        """Store the days and the factor applied to every price."""
        super().__init__(days)
        self.factor = factor

    def fetch_daily(self, symbol, start, end):
        """Return the days in range with prices multiplied by the factor."""
        return [
            PriceRow(r.symbol, r.date, r.open * self.factor, r.high * self.factor,
                     r.low * self.factor, r.close * self.factor, r.adj_close * self.factor,
                     r.volume)
            for r in super().fetch_daily(symbol, start, end)
        ]


def test_update_reloads_history_after_a_restatement(repo):
    """A dividend or split changes old adjusted prices: reload the whole history."""
    kwargs = {"end": date(2026, 1, 9), "sleep": lambda s: None}
    run(DatedSource(days(2, 3, 4, 5, 6, 7)), repo, end=date(2026, 1, 7))
    source = RestatingSource(days(2, 3, 4, 5, 6, 7, 8), factor=0.5)
    report = update_history(source, repo, INSTRUMENTS, **kwargs)
    assert [r.restated for r in report.results] == [True, True, True]
    assert len(report.restated) == 3 and not report.failed
    # Days older than the overlap window were rewritten too.
    first = repo.get_prices(["ASML.AS"], date(2026, 1, 2), date(2026, 1, 2))[0]
    assert (first.close, first.adj_close) == (0.75, 0.75)
    assert any(call[1] == EARLIEST_DATE for call in source.calls)
    # The next update finds nothing changed.
    again = update_history(RestatingSource(days(2, 3, 4, 5, 6, 7, 8), 0.5), repo, INSTRUMENTS,
                           **kwargs)
    assert not again.restated and again.total_new_rows == 0


def test_update_does_not_reload_when_only_the_last_day_changed(repo):
    """An unfinished last day is overwritten without reloading everything."""
    repo.upsert_instruments(INSTRUMENTS)
    run(DatedSource(days(5, 6, 7)), repo, end=date(2026, 1, 7))
    repo.upsert_prices([PriceRow("^AEX", date(2026, 1, 7), 1.0, 2.0, 0.5, 1.2, 1.2, 0)])
    source = DatedSource(days(5, 6, 7))
    report = update_history(source, repo, INSTRUMENTS[:1], end=date(2026, 1, 9),
                            sleep=lambda s: None)
    assert not report.restated
    assert len(source.calls) == 1


def test_update_on_a_weekend_is_not_an_error(repo):
    """Friday stored, Sunday update: the source has no newer day and that is fine."""
    friday, sunday = date(2026, 1, 9), date(2026, 1, 11)
    run(DatedSource([date(2026, 1, 8), friday]), repo, end=friday)

    class Closed(DatedSource):
        def fetch_daily(self, symbol, start, end):
            raise EmptyResultError("market closed")

    report = update_history(Closed([]), repo, INSTRUMENTS, end=sunday, sleep=lambda s: None)
    assert not report.failed and report.total_new_rows == 0
    assert repo.get_last_date("^AEX") == friday


def test_update_over_a_holiday_gap_only_adds_new_days(repo):
    """A gap of non-trading days is neither filled in nor reported."""
    run(DatedSource(days(2, 5)), repo, end=date(2026, 1, 5))  # 3rd and 4th: weekend
    report = update_history(DatedSource(days(2, 5, 9)), repo, INSTRUMENTS, end=date(2026, 1, 9),
                            sleep=lambda s: None)
    assert report.total_new_rows == 3 and not report.failed
    assert [r.date for r in repo.get_prices(["^AEX"])] == days(2, 5, 9)
