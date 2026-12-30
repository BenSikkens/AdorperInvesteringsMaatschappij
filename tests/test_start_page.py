"""Tests for the start page: the choices, the two overviews, the way back and the keyboard."""

import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

from aexapp.instruments import load_instruments  # noqa: E402
from aexapp.repository import Instrument, PriceRepository, PriceRow  # noqa: E402
from aexapp.ui.main_window import (  # noqa: E402
    INDICES,
    SHORTLIST,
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
    """The bundled list offers both indexes, each with the index first and then its stocks."""
    instruments = load_instruments()
    (aex, aex_symbols), (dax, dax_symbols) = index_members(instruments)
    assert (aex, dax) == ("AEX", "DAX")
    assert aex_symbols[0] == "^AEX" and len(aex_symbols) == 26
    assert dax_symbols[0] == "^GDAXI" and len(dax_symbols) == 41
    assert sorted(aex_symbols + dax_symbols) == sorted(i.symbol for i in instruments)


def test_a_second_index_becomes_a_second_choice(qapp):
    """The list of indices follows the data, so another index needs no change to the code."""
    found = index_members([*INSTRUMENTS, Instrument("^GDAXI", "DAX Index", "index")])
    assert [label for label, _ in found] == ["AEX", "DAX"]
    window = MainWindow(list, indexes=[IndexOverview(label, list, len(symbols) - 1)
                                       for label, symbols in found])
    assert [b.text() for b in window.start_page.buttons] == ["Indices", "My shortlist"]
    assert [b.text() for b in window.index_screen.buttons] == [
        "AEX (2 stocks)", "DAX (0 stocks)"]


def test_opens_on_the_start_page_with_the_name_and_no_table(qapp, repo):
    """Both names and both choices are there, and no price table yet."""
    window = make_window(repo)
    texts = [label.text() for label in window.start_page.findChildren(QLabel)]
    assert "AI-mij" in texts and "Adorper Investerings Maatschappij" in texts
    assert [b.text() for b in window.start_page.buttons] == ["Indices", "My shortlist"]
    assert window.view is None
    assert not window.table.isVisible()
    assert not window.back_button.isVisible() and not window.edit_button.isVisible()
    assert "Data as of" in window.as_of_label.text()
    window.close()


def test_aex_shows_everything_and_the_shortlist_only_the_chosen(qapp, repo):
    """A choice saved earlier is kept; the AEX overview ignores it."""
    window = make_window(repo, Saved(["B.AS"]))
    window.start_page.indices_button.click()
    assert window.view == INDICES and not window.table.isVisible()
    assert window.heading.text() == "Indices" and "Data as of" in window.as_of_label.text()
    window.index_screen.buttons[0].click()
    assert shown(window) == ["^AEX", "A.AS", "B.AS"]
    assert window.table.isVisible() and window.heading.text() == "AEX"
    assert not window.edit_button.isVisible()
    assert "Indices" in window.back_button.text()
    window.back_button.click()
    assert window.view == INDICES and not window.table.isVisible()
    assert "Start page" in window.back_button.text()
    window.back_button.click()
    assert window.view is None
    window.start_page.shortlist_button.click()
    assert window.view == SHORTLIST and shown(window) == ["B.AS"]
    assert window.edit_button.isVisible()
    window.close()


@pytest.mark.parametrize("nothing", [None, []])
def test_an_empty_shortlist_says_so_and_offers_to_choose(qapp, repo, monkeypatch, nothing):
    """Without chosen stocks the page asks for them, with nothing ticked beforehand."""
    saved = Saved(nothing)
    window = make_window(repo, saved)
    window.show_shortlist()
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
    window.start_page.buttons[0].setFocus()
    QApplication.processEvents()
    QTest.keyClick(window.start_page.buttons[0], Qt.Key_Return)
    QApplication.processEvents()
    assert window.view == INDICES and window.index_screen.buttons[0].hasFocus()
    QTest.keyClick(window.index_screen.buttons[0], Qt.Key_Return)
    QApplication.processEvents()
    assert window.view == 0 and window.table.hasFocus()
    QTest.keyClick(window.table, Qt.Key_Escape)
    QApplication.processEvents()
    assert window.view == INDICES and window.index_screen.buttons[0].hasFocus()
    QTest.keyClick(window.index_screen.buttons[0], Qt.Key_Escape)
    QApplication.processEvents()
    assert window.view is None
    assert window.start_page.buttons[0].hasFocus()
    QTest.keyClick(window.start_page.buttons[0], Qt.Key_Tab)
    assert window.start_page.shortlist_button.hasFocus()
    QTest.keyClick(window.start_page.shortlist_button, Qt.Key_Space)
    assert window.view == SHORTLIST
    window.close()


def test_many_indices_scroll_and_the_focus_stays_in_view(qapp):
    """A long list scrolls; coming back from the last index shows its button."""
    window = MainWindow(list, indexes=[IndexOverview(f"I{n}", list) for n in range(30)])
    window.resize(1000, 500)
    window.show()
    window.activateWindow()
    window.show_index(29)
    window.go_back()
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
    """The real wiring opens on the start page with both indexes."""
    from aexapp import app
    from aexapp.settings import Settings

    repository = PriceRepository.at_path(tmp_path / "app.db")
    try:
        window = app._build_window(repository, Settings(tmp_path / "settings.json"))
        window.reload()
        assert window.view is None
        assert [b.text() for b in window.start_page.buttons] == ["Indices", "My shortlist"]
        assert [b.text() for b in window.index_screen.buttons] == [
            "AEX (25 stocks)", "DAX (40 stocks)"]
        window.show_index(0)
        assert window.proxy.rowCount() == 26
        window.show_index(1)
        assert window.proxy.rowCount() == 41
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
