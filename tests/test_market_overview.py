"""Tests for the market overview on the start page and the settings window."""

from datetime import date

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from aexapp.repository import Instrument, PriceRepository, PriceRow
from aexapp.settings import Settings
from aexapp.ui.main_window import IndexChoice, IndexOverview, MainWindow, WatchlistChoice
from aexapp.ui.markets_panel import NO_PRICES
from aexapp.ui.watchlist_model import COLUMNS
from aexapp.watchlist import build_watchlist, list_choices

INDEXES = [("AEX", "^AEX"), ("DAX", "^GDAXI"), ("AMS Next 20", "ASCX.AS"),
           ("Euro Stoxx 50", "^STOXX50E")]


@pytest.fixture(scope="module")
def qapp():
    """Return the one Qt application of the test run."""
    return QApplication.instance() or QApplication([])


@pytest.fixture
def repo(tmp_path):
    """Give made-up prices for all indices but the last, and for one stock."""
    repository = PriceRepository.at_path(tmp_path / "markets.db")
    repository.upsert_instruments(
        [*(Instrument(s, f"{label} Index", "index") for label, s in INDEXES),
         Instrument("A.AS", "Alpha", "stock")])
    repository.upsert_prices([
        PriceRow(s, date(2026, 12, day), 1, 2, 0.5, price, price, 10)
        for s in [*(s for _, s in INDEXES[:-1]), "A.AS"]
        for day, price in ((28, 19000.0), (29, 19880.5))])
    yield repository
    repository.close()


def make_window(repo, unused=(), shortlist=("A.AS",), **kwargs):
    """Build and show a window wired like the app, at 1300 by 640."""
    window = MainWindow(
        lambda: build_watchlist(repo, list(shortlist)),
        indexes=[IndexOverview(label, lambda s=symbol: build_watchlist(repo, [s, "A.AS"]),
                               1, (symbol, "A.AS")) for label, symbol in INDEXES],
        watchlist_choice=WatchlistChoice(
            choices=lambda: list_choices(repo), current=lambda: list(shortlist),
            save=lambda symbols: True),
        index_choice=IndexChoice(unused=lambda: set(unused), save=lambda s: True),
        load_markets=lambda symbols: build_watchlist(repo, symbols), **kwargs)
    window.resize(1300, 640)
    window.reload()
    window.show()
    window.activateWindow()
    QApplication.processEvents()
    return window


def cell(window, row, title):
    """Return what a cell of the markets table says."""
    model = window.start_page.markets.model
    return model.index(row, COLUMNS.index(title)).data()


def names(window):
    """Return the names in the markets table."""
    return [cell(window, r, "Name")
            for r in range(window.start_page.markets.model.rowCount())]


def test_a_row_for_every_used_index(qapp, repo):
    """Name, last close, signed change with an arrow and trend; unused indices are left out."""
    window = make_window(repo, unused={"^GDAXI"})
    markets = window.start_page.markets
    assert markets.isVisible()
    assert names(window) == ["AEX", "AMS Next 20", "Euro Stoxx 50"]
    assert cell(window, 0, "Last close") == "19,880.50"
    assert cell(window, 0, "Change") == "\u25b2 +4.63%"
    assert cell(window, 2, "Last close") == NO_PRICES
    shown = [c for c in COLUMNS if not markets.table.isColumnHidden(COLUMNS.index(c))]
    assert shown == ["Name", "Last close", "Change", "Trend"]
    window.close()


def test_no_index_in_use_says_so(qapp, repo):
    """The panel explains how to get rows."""
    window = make_window(repo, unused={s for _, s in INDEXES})
    assert window.start_page.markets.note.isVisible() and names(window) == []
    window.close()


def test_enter_opens_an_index_and_escape_comes_back_to_its_row(qapp, repo):
    """The keyboard goes from a market to its overview and back."""
    window = make_window(repo)
    table = window.start_page.markets.table
    window.start_page.markets.select(1)
    table.setFocus()
    QApplication.processEvents()
    QTest.keyClick(table, Qt.Key_Return)
    QApplication.processEvents()
    assert window.view == 1 and window.heading.text() == "DAX"
    assert "Start page" in window.back_button.text()
    assert not window.start_page.header.isVisible()
    QTest.keyClick(window.table, Qt.Key_Escape)
    QApplication.processEvents()
    assert window.view is None and table.hasFocus() and table.currentIndex().row() == 1
    table.doubleClicked.emit(window.start_page.markets.model.index(0, 0))
    assert window.view == 0
    window.close()


def test_from_the_list_of_indices_back_goes_to_the_list(qapp, repo):
    """Only an index opened from the markets returns to the start page."""
    window = make_window(repo)
    window.show_indices()
    window.show_index(0)
    assert "Indices" in window.back_button.text()
    window.close()


def test_the_rows_follow_new_prices(qapp, repo):
    """After an update the panel shows the new close."""
    window = make_window(repo)
    repo.upsert_prices([PriceRow("^AEX", date(2026, 12, 30), 1, 2, 0.5, 20000.0, 20000.0, 1)])
    window.reload()
    assert cell(window, 0, "Last close") == "20,000.00"
    window.close()


@pytest.mark.parametrize("points", [1.0, 1.5])
def test_both_panels_fit_with_a_large_font(qapp, repo, points):
    """At 1300 by 640 nothing is cut off and nothing scrolls sideways."""
    normal = qapp.font()
    bigger = qapp.font()
    bigger.setPointSizeF(normal.pointSizeF() * points)
    qapp.setFont(bigger)
    try:
        window = make_window(repo)
        assert window.width() == 1300 and window.height() == 640
        for table, model in ((window.start_page.markets.table,
                              window.start_page.markets.model),
                             (window.table, window.proxy)):
            assert table.horizontalScrollBar().maximum() == 0
            for title in ("Name", "Last close", "Change"):
                column = COLUMNS.index(title)
                for row in range(model.rowCount()):
                    text = str(model.index(row, column).data())
                    assert table.columnWidth(column) > table.fontMetrics().horizontalAdvance(
                        text), (title, text)
        window.close()
    finally:
        qapp.setFont(normal)


def test_folding_the_shortlist_gives_the_markets_the_width(qapp, repo):
    """The markets panel grows when the shortlist is folded away."""
    window = make_window(repo)
    narrow = window.start_page.width()
    window.side.handle.click()
    for _ in range(100):
        if not window.side.folding:
            break
        QTest.qWait(20)
    QApplication.processEvents()
    assert window.start_page.width() > narrow + 200
    window.close()


def test_the_settings_are_in_their_own_window(qapp, repo, tmp_path):
    """The tick boxes are not on the start page, and "Settings" shows them."""
    settings = Settings(tmp_path / "settings.json")
    window = make_window(repo)
    assert not window.link_box.isVisible() and not window.rendering_box.isVisible()
    window.start_page.settings_button.click()
    assert window.settings_dialog.isVisible() and window.link_box.isVisible()
    assert window.link_box.isChecked() and settings.software_rendering is False
    window.link_box.setChecked(False)
    assert not window.linker.enabled
    window.settings_dialog.close()
    window.close()
