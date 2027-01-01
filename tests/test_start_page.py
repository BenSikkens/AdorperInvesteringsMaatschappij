"""Tests for the start page: the choices, the two overviews, the way back and the keyboard."""

import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.instruments import load_instruments  # noqa: E402
from aexapp.repository import Instrument, PriceRepository, PriceRow  # noqa: E402
from aexapp.ui.main_window import (  # noqa: E402
    INDICES,
    IndexOverview,
    MainWindow,
    WatchlistChoice,
)
from aexapp.ui.watchlist_dialog import WatchlistDialog  # noqa: E402
from aexapp.ui.welcome_dialog import WelcomeDialog  # noqa: E402
from aexapp.watchlist import build_watchlist, index_members, list_choices  # noqa: E402

INSTRUMENTS = [
    Instrument("B.AS", "Beta", "stock"),
    Instrument("^AEX", "AEX Index", "index"),
    Instrument("A.AS", "Alpha", "stock"),
]


@pytest.fixture(scope="module")
def qapp():
    """Return the one Qt application of the test run.

    :returns: The application.
    """
    return QApplication.instance() or QApplication([])


@pytest.fixture
def repo(tmp_path):
    """Give a repository with three instruments and two days of prices.

    :returns: The repository, disposed of afterwards.
    """
    repository = PriceRepository.at_path(tmp_path / "start.db")
    repository.upsert_instruments(INSTRUMENTS)
    repository.upsert_prices([
        PriceRow(i.symbol, date(2026, 12, 1) + timedelta(days=day), 1, 2, 0.5, 1.5, 1.5, 100)
        for i in INSTRUMENTS for day in range(2)
    ])
    yield repository
    repository.close()


class Saved:
    """A watchlist store in memory.

    :param symbols: What is saved already, or ``None`` if the user never chose.
    """

    def __init__(self, symbols=None):
        """Remember the starting selection."""
        self.symbols = symbols

    def save(self, symbols):
        """Keep a selection.

        :returns: ``True``, as a successful save does.
        """
        self.symbols = list(symbols)
        return True


def make_window(repo, saved=None, **kwargs):
    """Build and show a window with a start page, wired like the app.

    :param repo: Stored instruments and prices.
    :param saved: The watchlist store.
    :returns: The window after its first reload.
    """
    saved = saved or Saved()
    indexes = [IndexOverview(label, lambda symbols=symbols: build_watchlist(repo, symbols))
               for label, symbols in index_members(INSTRUMENTS)]
    window = MainWindow(
        load_entries=lambda: build_watchlist(repo, saved.symbols),
        watchlist_choice=WatchlistChoice(
            choices=lambda: list_choices(repo), current=lambda: saved.symbols, save=saved.save),
        indexes=indexes, **kwargs)
    window.reload()
    window.show()
    window.activateWindow()
    QApplication.processEvents()
    return window


def shown(window):
    """Return the symbols in the table.

    :returns: Tickers, top to bottom.
    """
    return [window.proxy.index(r, 1).data() for r in range(window.proxy.rowCount())]


def test_index_members_come_from_the_instrument_list():
    """The bundled list offers every index, each with the index first and then its stocks."""
    instruments = load_instruments()
    found = index_members(instruments)
    assert [(label, symbols[0], len(symbols)) for label, symbols in found[:4]] == [
        ("AEX", "^AEX", 31), ("AMX", "^AMX", 26), ("AMS Next 20", "ASCX.AS", 21),
        ("DAX", "^GDAXI", 41)]
    assert {s for _, symbols in found for s in symbols} == {i.symbol for i in instruments}


def test_a_second_index_becomes_a_second_choice(qapp):
    """The list of indices follows the data, so another index needs no change to the code."""
    found = index_members([*INSTRUMENTS, Instrument("^GDAXI", "DAX Index", "index")])
    assert [label for label, _ in found] == ["AEX", "DAX"]
    window = MainWindow(list, indexes=[IndexOverview(label, list, len(symbols) - 1)
                                       for label, symbols in found])
    assert window.start_page.indices_button.text() == "Indices"
    assert [b.text() for b in window.index_screen.buttons] == [
        "AEX (2 stocks)", "DAX (0 stocks)"]


def test_an_ampersand_in_an_index_name_is_shown(qapp):
    """"S&P 500" keeps its "&": Qt would otherwise read it as a shortcut for the "P"."""
    window = MainWindow(list, indexes=[IndexOverview("S&P 500", list, 503)])
    assert window.index_screen.buttons[0].text() == "S&&P 500 (503 stocks)"
    window.close()


def columns(window):
    """Return the headings of the columns on screen.

    :returns: Titles, left to right.
    """
    return [window.model.headerData(c, Qt.Horizontal)
            for c in range(window.model.columnCount()) if not window.table.isColumnHidden(c)]


def test_opens_on_the_start_page_with_the_name_and_the_shortlist(qapp, repo):
    """The names, the way to the indices and the chosen stocks with four figures."""
    window = make_window(repo, Saved(["B.AS"]))
    logo = window.start_page.logo
    assert logo.isVisible() and logo.accessibleName() == "Adorper Investerings Maatschappij"
    assert window.view is None
    assert window.heading.text() == "My shortlist" and window.heading.isVisible()
    assert shown(window) == ["B.AS"]
    assert columns(window) == ["Name", "Last close", "Change", "Trend"]
    assert window.proxy.index(0, 3).data().startswith("\u25a0")  # a sign, not only a colour
    assert window.edit_button.isVisible() and not window.back_button.isVisible()
    assert "Data as of" in window.as_of_label.text()
    window.close()


def test_an_index_shows_everything_and_the_way_back_restores_the_shortlist(qapp, repo):
    """An overview has all stocks and columns; the start page only the chosen ones."""
    window = make_window(repo, Saved(["B.AS"]))
    window.start_page.indices_button.click()
    assert window.view == INDICES and not window.table.isVisible()
    assert not window.start_page.isVisible() and not window.edit_button.isVisible()
    assert window.heading.text() == "Indices" and "Data as of" in window.as_of_label.text()
    window.index_screen.buttons[0].click()
    overview = window.index_windows[0]
    assert overview.isVisible() and overview.windowTitle() == "AEX"
    assert [e.symbol for e in overview.table.shown_entries()] == ["^AEX", "A.AS", "B.AS"]
    assert not any(overview.table.isColumnHidden(c) for c in range(13))
    assert window.view == INDICES and "Start page" in window.back_button.text()
    overview.close()
    window.back_button.click()
    assert window.view is None and shown(window) == ["B.AS"] and len(columns(window)) == 4
    window.close()


def test_a_shortlist_row_opens_its_chart_and_can_be_compared(qapp, repo):
    """Enter and a double-click work on the start page as in an overview."""
    prices = lambda symbol: repo.get_prices([symbol])  # noqa: E731
    window = make_window(repo, Saved(["A.AS", "B.AS"]), load_prices=prices)
    window.table.selectRow(0)
    window.table.setFocus()
    QApplication.processEvents()
    QTest.keyClick(window.table, Qt.Key_Return)
    window.table.doubleClicked.emit(window.proxy.index(1, 0))
    assert len(window.charts) == 2
    window.table.clearSelection()
    window.table.selectRow(0)
    assert window.selected_symbols() == ["A.AS"]    # though nine columns are hidden
    assert window.compare_button.isEnabled()
    window.compare_button.click()
    assert window.charts[-1].windowTitle() == "Compare: ^AEX, A.AS"
    for chart in list(window.charts):
        chart.close()
    window.close()


@pytest.mark.parametrize("points", [1.0, 1.5])
def test_a_long_shortlist_scrolls_under_the_title(qapp, repo, points):
    """Also with a large font a few rows are in view and the rest can be scrolled to."""
    many = [Instrument(f"S{n:02}.AS", f"Stock {n:02}", "stock") for n in range(30)]
    repo.upsert_instruments(many)
    normal = qapp.font()
    bigger = qapp.font()
    bigger.setPointSizeF(normal.pointSizeF() * points)
    qapp.setFont(bigger)
    try:
        window = make_window(repo, Saved([i.symbol for i in many]))
        window.resize(1300, 640)
        QApplication.processEvents()
        assert window.height() <= 700
        assert window.table.viewport().height() >= 4 * window.table.rowHeight(0)
        assert window.table.verticalScrollBar().maximum() > 0
        window.close()
    finally:
        qapp.setFont(normal)


@pytest.mark.parametrize("nothing", [None, []])
def test_an_empty_shortlist_says_so_and_offers_to_choose(qapp, repo, monkeypatch, nothing):
    """Without chosen stocks the start page asks for them, with nothing ticked beforehand."""
    saved = Saved(nothing)
    window = make_window(repo, saved)
    assert not window.edit_button.isVisible() and "Data as of" in window.as_of_label.text()
    assert window.pages.currentWidget() is window.empty_shortlist
    assert window.choose_button.isVisible() and not window.table.isVisible()
    assert not window.compare_button.isVisible()

    def tick_alpha(dialog):
        """Check that nothing is ticked, then tick Alpha."""
        assert dialog.selected_symbols() == []
        for i in range(dialog.list.count()):
            item = dialog.list.item(i)
            if item.data(Qt.UserRole) == "A.AS":
                item.setCheckState(Qt.Checked)
        return WatchlistDialog.Accepted

    monkeypatch.setattr(WatchlistDialog, "exec", tick_alpha)
    window.choose_button.click()
    assert saved.symbols == ["A.AS"]
    assert window.table.isVisible() and shown(window) == ["A.AS"]
    window.close()


def test_the_whole_round_trip_works_with_the_keyboard(qapp, repo):
    """Enter opens a choice, the table gets the focus, and Escape goes back a step at a time."""
    window = make_window(repo, Saved(["A.AS"]))
    first = window.start_page.indices_button
    first.setFocus()
    QApplication.processEvents()
    QTest.keyClick(first, Qt.Key_Return)
    QApplication.processEvents()
    assert window.view == INDICES and window.index_screen.buttons[0].hasFocus()
    QTest.keyClick(window.index_screen.buttons[0], Qt.Key_Return)
    QApplication.processEvents()
    overview = window.index_windows[0]
    assert overview.table.hasFocus()
    QTest.keyClick(overview.table, Qt.Key_Escape)
    QApplication.processEvents()
    assert window.view == INDICES and window.index_screen.buttons[0].hasFocus()
    QTest.keyClick(window.index_screen.buttons[0], Qt.Key_Escape)
    QApplication.processEvents()
    assert window.view is None and first.hasFocus()
    # This window has no markets panel; the fold strip of the shortlist follows the header.
    for expected in (window.start_page.settings_button, window.side.handle, window.edit_button,
                     window.table):
        QTest.keyClick(QApplication.focusWidget(), Qt.Key_Tab)
        assert expected.hasFocus()
    window.close()


def test_many_indices_scroll_and_the_focus_stays_in_view(qapp):
    """A long list scrolls; coming back from the last index shows its button."""
    window = MainWindow(list, indexes=[IndexOverview(f"I{n}", list) for n in range(30)])
    window.resize(1000, 500)
    window.show()
    window.activateWindow()
    window.show_indices()
    window.show_index(29).close()
    QApplication.processEvents()
    last = window.index_screen.buttons[29]
    assert last.hasFocus() and not last.visibleRegion().isEmpty()
    window.close()


def test_update_now_is_on_the_start_page(qapp, repo):
    """The update button stays reachable before a choice is made."""
    window = make_window(repo, update_task=lambda progress, cancel: None)
    assert window.update_button.isVisible()
    window.close()


def test_the_app_wires_the_start_page(qapp, tmp_path):
    """The real wiring opens on the start page with every index."""
    from aexapp import app
    from aexapp.settings import Settings

    repository = PriceRepository.at_path(tmp_path / "app.db")
    try:
        window = app._build_window(repository, Settings(tmp_path / "settings.json"))
        window.reload()
        assert window.view is None
        assert window.view is None and window.heading.text() == "My shortlist"
        screen = window.index_screen
        texts = [b.text() for b in screen.buttons]
        assert texts[:4] == [
            "AEX (30 stocks)", "AMX (25 stocks)", "AMS Next 20 (20 stocks)", "DAX (40 stocks)"]
        assert len(texts) == 35 and "CAC 40 (40 stocks)" in texts
        assert [label.text() for label in screen.region_labels] == [
            "Netherlands", "Germany", "Belgium and France", "Europe-wide", "Southern Europe",
            "Other euro area", "Non-euro Europe", "United States", "Rest of the world"]
        assert [box.isChecked() for box in screen.use_boxes[:4]] == [True, False, False, True]
        assert not any(box.isChecked() for box in screen.use_boxes[4:])
        assert window.show_index(0).table.proxy.rowCount() == 31
        assert window.show_index(3).table.proxy.rowCount() == 41
        window.close()
    finally:
        repository.close()


def test_the_first_download_is_offered_from_the_start_page(qapp, repo, tmp_path, monkeypatch):
    """With no prices yet the welcome screen still comes, and declining says what to do."""
    empty = PriceRepository.at_path(tmp_path / "empty.db")
    empty.upsert_instruments(INSTRUMENTS)
    shown_welcome = []
    monkeypatch.setattr(
        WelcomeDialog, "exec",
        lambda self: shown_welcome.append(1) or WelcomeDialog.Rejected)
    try:
        window = make_window(empty, update_task=lambda progress, cancel: None,
                             show_welcome=True)
        window.start()
        assert shown_welcome == [1]
        assert window.view is None and "Update now" in window.as_of_label.text()
        window.close()
    finally:
        empty.close()
