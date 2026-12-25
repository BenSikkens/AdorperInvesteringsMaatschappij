"""Tests for the watchlist data and the table model/window (offscreen Qt)."""

import os
from datetime import date

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEventLoop, Qt, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.refresh import RefreshResult, Status  # noqa: E402
from aexapp.repository import Instrument, PriceRepository, PriceRow  # noqa: E402
from aexapp.ui.main_window import MainWindow  # noqa: E402
from aexapp.ui.watchlist_model import (  # noqa: E402
    SORT_ROLE,
    WatchlistModel,
    WatchlistSortProxy,
    format_change,
)
from aexapp.watchlist import WatchlistEntry, build_watchlist  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def price(symbol, day, close):
    """Build a price row with all fields set to ``close``."""
    return PriceRow(symbol, day, close, close, close, close, close, 1000)


@pytest.fixture
def repo(tmp_path):
    """A repository with an index, two stocks (one without prices)."""
    r = PriceRepository.at_path(tmp_path / "w.db")
    r.upsert_instruments([
        Instrument("^AEX", "AEX Index", "index"),
        Instrument("ASML.AS", "ASML Holding"),
        Instrument("EMPTY.AS", "No Prices"),
    ])
    r.upsert_prices([
        price("^AEX", date(2026, 12, 21), 900.0),
        price("^AEX", date(2026, 12, 22), 909.0),
        price("ASML.AS", date(2026, 12, 21), 1000.0),
        price("ASML.AS", date(2026, 12, 22), 990.0),
    ])
    yield r
    r.close()


def test_build_watchlist_computes_change(repo):
    """Last close, change versus the previous close and the date are computed."""
    entries = {e.symbol: e for e in build_watchlist(repo)}
    assert entries["^AEX"].last_close == 909.0
    assert entries["^AEX"].change_pct == pytest.approx(1.0)
    assert entries["ASML.AS"].change_pct == pytest.approx(-1.0)
    assert entries["ASML.AS"].as_of == date(2026, 12, 22)


def test_build_watchlist_keeps_instruments_without_prices(repo):
    """An instrument with no data is listed with empty values, not dropped."""
    entry = {e.symbol: e for e in build_watchlist(repo)}["EMPTY.AS"]
    assert entry.last_close is None and entry.change_pct is None and entry.as_of is None


def test_build_watchlist_order_and_symbol_filter(repo):
    """Default order puts the index first; a symbol list picks and orders rows."""
    assert build_watchlist(repo)[0].symbol == "^AEX"
    picked = build_watchlist(repo, ["ASML.AS", "NOPE.AS", "^AEX"])
    assert [e.symbol for e in picked] == ["ASML.AS", "^AEX"]


def test_build_watchlist_single_price_has_no_change(tmp_path):
    """With only one stored day there is no change to show."""
    r = PriceRepository.at_path(tmp_path / "one.db")
    r.upsert_instruments([Instrument("A.AS", "A")])
    r.upsert_prices([price("A.AS", date(2026, 1, 5), 10.0)])
    assert build_watchlist(r)[0].change_pct is None
    r.close()


def test_build_watchlist_empty_database(tmp_path):
    """An empty database gives an empty list."""
    r = PriceRepository.at_path(tmp_path / "e.db")
    assert build_watchlist(r) == []
    r.close()


def test_format_change_uses_symbols_not_only_colour():
    """Gains, losses and flat days each have a distinct arrow/sign."""
    assert format_change(1.234) == "▲ +1.23%"
    assert format_change(-0.5) == "▼ -0.50%"
    assert format_change(0.0) == "■ 0.00%"
    assert format_change(0.001) == "■ 0.00%"
    assert format_change(None) == "-"


def entries():
    """Three sample entries, one without data."""
    return [
        WatchlistEntry("B.AS", "Beta", 20.0, -2.0, date(2026, 12, 22)),
        WatchlistEntry("A.AS", "alpha", 5.0, 3.0, date(2026, 12, 21)),
        WatchlistEntry("N.AS", "None", None, None, None),
    ]


def test_model_columns_and_text(qapp):
    """The model shows name, symbol, last close, change and date."""
    model = WatchlistModel(entries())
    assert [model.headerData(i, Qt.Horizontal) for i in range(5)] == [
        "Name", "Symbol", "Last close", "Change", "Date"]
    row = [model.index(0, c).data() for c in range(5)]
    assert row == ["Beta", "B.AS", "20.00", "▼ -2.00%", "2026-12-22"]
    assert model.index(2, 2).data() == "-"
    assert model.index(2, 4).data() == "no data"


@pytest.mark.parametrize("column, order, expected", [
    (2, Qt.AscendingOrder, ["A.AS", "B.AS", "N.AS"]),
    (2, Qt.DescendingOrder, ["B.AS", "A.AS", "N.AS"]),
    (3, Qt.DescendingOrder, ["A.AS", "B.AS", "N.AS"]),
    (0, Qt.AscendingOrder, ["A.AS", "B.AS", "N.AS"]),  # case-insensitive names
    (4, Qt.AscendingOrder, ["A.AS", "B.AS", "N.AS"]),
])
def test_sorting_is_numeric_and_empty_cells_stay_last(qapp, column, order, expected):
    """Sorting uses raw values and keeps empty cells at the bottom both ways."""
    proxy = WatchlistSortProxy()
    proxy.setSourceModel(WatchlistModel(entries()))
    proxy.setSortRole(SORT_ROLE)
    proxy.sort(column, order)
    assert [proxy.index(r, 1).data() for r in range(3)] == expected


def test_window_shows_rows_and_data_date(qapp):
    """The window lists the rows and states the date of the data."""
    window = MainWindow(entries)
    window.reload()
    assert window.proxy.rowCount() == 3
    assert "2026-12-22" in window.as_of_label.text()


def test_window_without_data_says_so(qapp):
    """With nothing stored the window says so instead of showing a date."""
    window = MainWindow(lambda: [])
    window.reload()
    assert window.as_of_label.text() == "No data stored yet."


def test_window_updates_in_background_and_shows_banner(qapp):
    """After the update the banner shows the outcome and rows are reloaded."""
    calls = []
    result = RefreshResult(Status.UNAVAILABLE, "Data source unavailable (test).", None, None, None)

    def load():
        calls.append(1)
        return entries()

    window = MainWindow(load, lambda progress: result)
    loop = QEventLoop()
    window.start()
    window._dialog.finished_update.connect(loop.quit)
    QTimer.singleShot(5000, loop.quit)
    loop.exec()
    window._dialog.wait()
    QApplication.processEvents()
    assert len(calls) == 2  # once at start, once after the update
    assert not window.banner.isHidden()
    assert "unavailable" in window.banner.text()


def test_window_shows_stored_data_when_update_crashes(qapp):
    """A crashing update leaves the stored data visible and explains it."""
    def boom(progress):
        raise RuntimeError("secret detail")

    window = MainWindow(entries, boom)
    loop = QEventLoop()
    window.start()
    window._dialog.finished_update.connect(loop.quit)
    QTimer.singleShot(5000, loop.quit)
    loop.exec()
    window._dialog.wait()
    QApplication.processEvents()
    assert window.proxy.rowCount() == 3
    assert "secret detail" not in window.banner.text()
    assert "stored data" in window.banner.text()


def test_window_starts_unsorted_in_the_given_order(qapp):
    """Before the user clicks a header the rows keep the order they were given."""
    window = MainWindow(entries)
    window.reload()
    assert [window.proxy.index(r, 1).data() for r in range(3)] == ["B.AS", "A.AS", "N.AS"]
