"""Tests for a second index: each stock is compared with its own, on screen and in checks."""

import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.checks import check_coverage  # noqa: E402
from aexapp.instruments import parse_instruments  # noqa: E402
from aexapp.repository import PriceRepository, PriceRow  # noqa: E402
from aexapp.ui.main_window import IndexOverview, MainWindow  # noqa: E402
from aexapp.watchlist import benchmarks_for, build_watchlist, index_members  # noqa: E402

INSTRUMENTS = parse_instruments(
    "symbol,name,type,currency,member_of\n"
    "^AEX,AEX Index,index,EUR,\n"
    "^GDAXI,DAX Index,index,EUR,\n"
    "A.AS,Alpha,stock,EUR,^AEX\n"
    "D.DE,Delta,stock,EUR,^GDAXI\n"
    "BOTH,Both,stock,EUR,^AEX;^GDAXI\n"
)
#: Growth per day of each instrument, so every one does differently.
GROWTH = {"^AEX": 0.001, "^GDAXI": 0.003, "A.AS": 0.002, "D.DE": 0.002, "BOTH": 0.002}


def rows(symbol, days=60, skip=()):
    """Make a steadily growing price history that ends on 2026-12-28.

    :param skip: Days left out, as on an exchange holiday.
    """
    found = []
    for i in range(days):
        day = date(2026, 12, 28) - timedelta(days=days - 1 - i)
        price = 100.0 * (1 + GROWTH[symbol]) ** i
        if day not in skip:
            found.append(PriceRow(symbol, day, price, price, price, price, price, 10))
    return found


@pytest.fixture(scope="module")
def qapp():
    """Provide the one Qt application."""
    return QApplication.instance() or QApplication([])


@pytest.fixture
def repo(tmp_path):
    """Provide a repository with both indexes and three stocks."""
    repository = PriceRepository.at_path(tmp_path / "two.db")
    repository.upsert_instruments(INSTRUMENTS)
    for instrument in INSTRUMENTS:
        repository.upsert_prices(rows(instrument.symbol))
    yield repository
    repository.close()


def make_window(repo):
    """Build a window with a start page for both indexes, wired like the app."""
    indexes = [
        IndexOverview(label, lambda symbols=symbols: build_watchlist(
            repo, symbols, benchmarks_for(INSTRUMENTS, symbols[0])))
        for label, symbols in index_members(INSTRUMENTS)
    ]
    window = MainWindow(
        lambda: build_watchlist(repo, None, benchmarks_for(INSTRUMENTS)),
        load_prices=lambda symbol: repo.get_prices([symbol]), indexes=indexes)
    window.reload()
    return window


def select(window, *symbols):
    """Select the rows of the given tickers."""
    window.table.clearSelection()
    model = window.table.selectionModel()
    for row in range(window.proxy.rowCount()):
        if window.proxy.index(row, 1).data() in symbols:
            model.select(window.proxy.index(row, 0),
                         model.SelectionFlag.Select | model.SelectionFlag.Rows)


def test_each_stock_is_compared_with_its_own_index(repo):
    """The DAX rises faster than these stocks, the AEX slower."""
    found = {e.symbol: e for e in build_watchlist(repo, None, benchmarks_for(INSTRUMENTS))}
    assert (found["A.AS"].benchmark, found["D.DE"].benchmark) == ("AEX", "DAX")
    assert found["A.AS"].relative["1M"].pct > 0 > found["D.DE"].relative["1M"].pct
    assert not found["^AEX"].relative and not found["^GDAXI"].relative
    assert found["^GDAXI"].benchmark == ""


def test_a_stock_in_two_indexes_follows_the_one_looked_at():
    """It counts for the first index, except in the other one's overview."""
    assert benchmarks_for(INSTRUMENTS)["BOTH"].label == "AEX"
    assert benchmarks_for(INSTRUMENTS, "^GDAXI")["BOTH"].label == "DAX"


@pytest.mark.parametrize(("view", "header", "tip"), [
    (0, "vs AEX 1M", "the AEX"),
    (1, "vs DAX 1M", "the DAX"),
    (None, "vs index 1M", "its index"),
])
def test_column_headers_name_the_index_shown(qapp, repo, view, header, tip):
    """An overview names its index; the mixed shortlist says "index"."""
    window = make_window(repo)
    if view is None:
        window.show_shortlist()
    else:
        window.show_index(view)
    assert window.model.headerData(8, Qt.Horizontal) == header
    assert tip in window.model.headerData(8, Qt.Horizontal, Qt.ToolTipRole)
    window.close()


@pytest.mark.parametrize(("chosen", "title"), [
    (("D.DE",), "Compare: ^GDAXI, D.DE"),
    (("A.AS",), "Compare: ^AEX, A.AS"),
    (("A.AS", "D.DE"), "Compare: ^AEX, A.AS, D.DE"),
])
def test_compare_uses_the_index_the_stocks_share(qapp, repo, chosen, title):
    """Stocks of one index are measured against it, a mix against the AEX."""
    window = make_window(repo)
    window.show_shortlist()
    select(window, *chosen)
    window.compare_button.click()
    compare = window.charts[-1]
    assert compare.windowTitle() == title
    label = "DAX" if "GDAXI" in title else "AEX"
    assert compare.rs_check.text() == f"Relative strength vs {label}"
    assert set(compare.relative) == set(chosen)
    compare.close()
    window.close()


def test_holidays_of_one_exchange_are_not_gaps_of_the_other(repo):
    """A day without German prices is no missing day when the AEX stocks traded."""
    holiday = date(2026, 12, 24)

    class Source:
        """Return made-up rows, the German ones without the holiday."""

        def fetch_daily(self, symbol, start, end):
            """Return the rows of one instrument."""
            german = symbol in ("^GDAXI", "D.DE")
            return rows(symbol, skip={holiday} if german else ())

    report = check_coverage(Source(), INSTRUMENTS, end=date(2026, 12, 28), pause=0)
    assert not report.with_gaps
    assert [i.symbol for i in report.items][:2] == ["^AEX", "^GDAXI"]
