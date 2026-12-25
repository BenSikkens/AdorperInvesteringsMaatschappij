"""Tests for the coverage and close-comparison checks (stubbed source, no network)."""

from datetime import date

import pytest

from aexapp.checks import (
    CoverageReport,
    check_coverage,
    compare_closes,
    format_comparison,
    format_coverage,
    load_reference_closes,
)
from aexapp.datasource import DataSource, EmptyResultError, SourceUnavailableError
from aexapp.repository import Instrument, PriceRow

INDEX = Instrument("^AEX", "AEX Index", "index")
A = Instrument("A.AS", "A")
B = Instrument("B.AS", "B")
BAD = Instrument("BAD.AS", "Bad ticker")
END = date(2026, 12, 23)


def rows(symbol, days, close=10.0):
    """Build rows for ``symbol`` on the given January 2026 day numbers."""
    return [PriceRow(symbol, date(2026, 1, d), close, close, close, close, close, 1) for d in days]


class Source(DataSource):
    """Serves canned rows or errors per symbol and records the request order."""

    name = "stub"

    def __init__(self, data):
        """Remember the canned data (rows or an exception per symbol)."""
        self.data = data
        self.order = []

    def fetch_daily(self, symbol, start, end):
        """Return the canned rows or raise the canned error."""
        self.order.append(symbol)
        result = self.data[symbol]
        if isinstance(result, Exception):
            raise result
        return result


def run(data, instruments, **kwargs):
    """Run :func:`check_coverage` with no pauses and a fixed end date."""
    source = Source(data)
    report = check_coverage(source, instruments, end=END, pause=0, **kwargs)
    return report, source


def test_index_is_fetched_first_and_all_found():
    """Fetch the index first, whatever the input order, and report no missing tickers."""
    data = {"^AEX": rows("^AEX", [5, 6]), "A.AS": rows("A.AS", [5, 6])}
    report, source = run(data, [A, INDEX])
    assert source.order == ["^AEX", "A.AS"]
    assert report.missing == [] and report.with_gaps == []
    assert "Missing or wrong tickers: none" in format_coverage(report)


def test_missing_and_wrong_tickers_are_listed_with_the_reason():
    """List instruments that return nothing or fail, naming the error."""
    data = {
        "^AEX": rows("^AEX", [5]),
        "A.AS": EmptyResultError("possibly delisted"),
        "B.AS": SourceUnavailableError("down"),
    }
    report, _ = run(data, [INDEX, A, B])
    assert [i.symbol for i in report.missing] == ["A.AS", "B.AS"]
    text = format_coverage(report)
    assert "Missing or wrong tickers:" in text and "  A.AS" in text and "  B.AS" in text
    assert "EmptyResultError: possibly delisted" in text


def test_days_missing_compared_with_the_index():
    """Count trading days the stock has no price for, within its own range."""
    data = {
        "^AEX": rows("^AEX", [2, 5, 6, 7, 8, 9]),
        "A.AS": rows("A.AS", [5, 7, 9]),  # lacks 6 and 8; days 2 is before its first day
    }
    report, _ = run(data, [INDEX, A])
    item = report.items[1]
    assert item.missing_days == (date(2026, 1, 6), date(2026, 1, 8))
    assert report.with_gaps == [item]
    assert "A.AS: 2 (2026-01-06, 2026-01-08)" in format_coverage(report)


def test_a_gap_in_the_index_itself_is_found():
    """Treat the days most instruments have as trading days, so the index can miss one too."""
    data = {
        "^AEX": rows("^AEX", [5, 7]),
        "A.AS": rows("A.AS", [5, 6, 7, 8]),
        "B.AS": rows("B.AS", [5, 6, 7, 8]),
    }
    report, _ = run(data, [INDEX, A, B])
    assert [i.symbol for i in report.with_gaps] == ["^AEX"]
    # day 6 is a gap inside its range; day 8 is a recent day it lags behind on
    assert report.items[0].missing_days == (date(2026, 1, 6), date(2026, 1, 8))


def test_stale_prices_are_flagged():
    """Flag an instrument whose last price is more than a week old."""
    data = {"^AEX": rows("^AEX", [5]), "A.AS": rows("A.AS", [5])}
    report, _ = run(data, [INDEX, A])
    assert [i.symbol for i in report.stale] == ["^AEX", "A.AS"]
    assert "Stale" in format_coverage(report)


def test_index_failure_does_not_break_the_stock_checks():
    """Still check the stocks (without gap detection) when the index fails."""
    data = {"^AEX": SourceUnavailableError("down"), "A.AS": rows("A.AS", [5, 6])}
    report, _ = run(data, [INDEX, A])
    assert [i.symbol for i in report.missing] == ["^AEX"]
    assert report.items[1].ok and report.items[1].missing_days == ()


def test_default_period_is_five_years():
    """Ask for five years of history unless told otherwise."""
    report = check_coverage(Source({"^AEX": rows("^AEX", [5])}), [INDEX], end=END, pause=0)
    assert isinstance(report, CoverageReport)
    assert (report.end - report.start).days == 365 * 5


def test_compare_closes_flags_differences_and_missing_days():
    """Report matches, a difference beyond the tolerance, and a day we have no price for."""
    prices = rows("A.AS", [5, 6], close=10.0)
    reference = [
        ("A.AS", date(2026, 1, 5), 10.004),  # within 0.005
        ("A.AS", date(2026, 1, 6), 10.25),   # different
        ("A.AS", date(2026, 1, 7), 10.0),    # no price
    ]
    results = compare_closes(prices, reference)
    assert [r.ok for r in results] == [True, False, False]
    assert results[1].difference == pytest.approx(-0.25)
    assert results[2].actual is None
    text = format_comparison(results)
    assert "DIFFERENT" in text and "NO PRICE" in text and "1 of 3 closes match" in text


def test_load_reference_closes_accepts_comma_decimals(tmp_path):
    """Read ``symbol,date,close`` rows, including a comma decimal mark."""
    path = tmp_path / "ref.csv"
    path.write_text("symbol,date,close\n^AEX,2026-12-23,\"1133,23\"\nA.AS,2026-12-22,12.5\n",
                    encoding="utf-8")
    assert load_reference_closes(path) == [
        ("^AEX", date(2026, 12, 23), 1133.23),
        ("A.AS", date(2026, 12, 22), 12.5),
    ]


@pytest.mark.parametrize(
    ("content", "message"),
    [("a,b,c\n", "header"), ("symbol,date,close\nA,not-a-date,1\n", "line 2"),
     ("symbol,date,close\nA,2026-01-01,abc\n", "line 2")],
)
def test_load_reference_closes_rejects_bad_files(tmp_path, content, message):
    """Reject a wrong header or an unreadable value, naming the line."""
    path = tmp_path / "ref.csv"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        load_reference_closes(path)


@pytest.fixture
def repo(tmp_path):
    """A repository with an index, two stocks (one without prices) and a week of closes."""
    from aexapp.repository import PriceRepository

    r = PriceRepository.at_path(tmp_path / "c.db")
    r.upsert_instruments([INDEX, Instrument("Z.AS", "Zeta"), Instrument("E.AS", "Empty")])
    r.upsert_prices(
        [PriceRow("^AEX", date(2026, 12, d), 1, 1, 1, 1000.0 + d, 1, 0) for d in range(14, 19)]
        + [PriceRow("Z.AS", date(2026, 12, d), 1, 1, 1, 10.0 + d / 100, 1, 1)
           for d in range(14, 19)]
    )
    yield r
    r.close()


def test_latest_closes_are_newest_first_index_first_and_limited(repo):
    """Each instrument gives its newest days, the index first; unknown data is empty."""
    from aexapp.checks import latest_closes

    entries = latest_closes(repo, days=3)
    assert [i.symbol for i, _ in entries] == ["^AEX", "E.AS", "Z.AS"]
    by_symbol = {i.symbol: rows for i, rows in entries}
    assert [r.date.day for r in by_symbol["^AEX"]] == [18, 17, 16]
    assert by_symbol["E.AS"] == []
    assert [i.symbol for i, _ in latest_closes(repo, ["Z.AS"])] == ["Z.AS"]


def test_format_latest_shows_close_date_and_no_data(repo):
    """The table lists each close with its date and says where nothing is stored."""
    from aexapp.checks import format_latest, latest_closes

    text = format_latest(latest_closes(repo, days=2))
    assert "^AEX" in text and "2026-12-18" in text and "1018.0000" in text
    assert "no data" in text
    assert "provisional" in text


def test_main_latest_and_stored_compare(repo, tmp_path, capsys):
    """``latest`` prints stored closes and ``compare --stored`` uses them, with no network."""
    from aexapp import checks

    db = tmp_path / "c.db"
    assert checks.main(["latest", "--db", str(db), "--days", "1", "--symbols", "^AEX"]) == 0
    assert "1018.0000" in capsys.readouterr().out
    reference = tmp_path / "ref.csv"
    reference.write_text("symbol,date,close\n^AEX,2026-12-18,1018.0\n^AEX,2026-12-17,1.0\n",
                         encoding="utf-8")
    code = checks.main(["compare", str(reference), "--stored", "--db", str(db)])
    out = capsys.readouterr().out
    assert code == 1
    assert "1 of 2 closes match" in out and "DIFFERENT" in out
