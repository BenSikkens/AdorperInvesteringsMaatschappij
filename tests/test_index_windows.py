"""Tests for the window of each index."""

from datetime import date

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from aexapp.repository import Instrument, PriceRepository, PriceRow
from aexapp.ui import main_window
from aexapp.ui.main_window import (
    DOWNLOAD_RUNNING,
    INDICES,
    ExportChoice,
    IndexChoice,
    IndexOverview,
    MainWindow,
)
from aexapp.watchlist import benchmarks_for, build_watchlist

INSTRUMENTS = [
    Instrument("^AEX", "AEX Index", "index"),
    Instrument("A.AS", "Alpha", "stock", member_of=("^AEX",)),
    Instrument("^GDAXI", "DAX Index", "index"),
    Instrument("D.DE", "Delta", "stock", member_of=("^GDAXI",)),
]
AEX, DAX = ["^AEX", "A.AS"], ["^GDAXI", "D.DE"]


@pytest.fixture(scope="module")
def qapp():
    """Return the one Qt application of the test run."""
    return QApplication.instance() or QApplication([])


def row(symbol, day, price=10.0):
    """Return one made-up day of prices."""
    return PriceRow(symbol, date(2026, 12, day), price, price, price, price, price, 5)


@pytest.fixture
def repo(tmp_path):
    """Give two indices with a stock each."""
    repository = PriceRepository.at_path(tmp_path / "w.db")
    repository.upsert_instruments(INSTRUMENTS)
    repository.upsert_prices([row(i.symbol, d) for i in INSTRUMENTS for d in (28, 29)])
    yield repository
    repository.close()


@pytest.fixture
def window(qapp, repo):
    """Build a main window wired like the app, on the list of indices."""
    unused = set()
    made = MainWindow(
        lambda: [],
        update_task=lambda progress, cancel: None,
        load_prices=lambda symbol: repo.get_prices([symbol]),
        indexes=[
            IndexOverview(label, lambda s=symbols: build_watchlist(
                repo, s, benchmarks_for(INSTRUMENTS, s[0])), 1, tuple(symbols))
            for label, symbols in (("AEX", AEX), ("DAX", DAX))],
        index_choice=IndexChoice(unused=lambda: set(unused),
                                 save=lambda chosen: unused.update(chosen) or True),
        export_choice=ExportChoice(export=lambda path, symbols: 0),
        today=lambda: date(2026, 12, 29))
    made.reload()
    made.show()
    made.activateWindow()
    made.show_indices()
    QApplication.processEvents()
    yield made
    made.close()
    QApplication.processEvents()


def symbols(overview):
    """Return the tickers in a window's table."""
    return [e.symbol for e in overview.table.shown_entries()]


def test_several_windows_and_no_second_one_for_the_same_index(window):
    """Each index has one window, titled with its name; the list stays."""
    window.index_screen.buttons[0].click()
    window.index_screen.buttons[1].click()
    aex, dax = window.index_windows[0], window.index_windows[1]
    assert (aex.windowTitle(), dax.windowTitle()) == ("AEX", "DAX")
    assert aex.isVisible() and dax.isVisible() and aex.isWindow() and aex.pos() != dax.pos()
    assert (symbols(aex), symbols(dax)) == (AEX, DAX)
    assert window.view == INDICES and window.index_screen.isVisible()
    aex.showMinimized()
    window.index_screen.buttons[0].click()
    assert window.index_windows[0] is aex and len(window.index_windows) == 2
    assert not aex.isMinimized()
    dax.close()
    assert aex.isVisible() and list(window.index_windows) == [0]


def test_charts_and_comparisons_come_from_the_window_asked(window):
    """A chart and a comparison use that window's rows; the focus comes back to it."""
    dax = window.show_index(1)
    dax.table.opened.emit(dax.table.shown_entries()[1])
    chart = window.charts[-1]
    assert "Delta" in chart.windowTitle()
    dax.table.selectRow(1)
    assert dax.compare_button.isEnabled()
    dax.compare_button.click()
    assert window.charts[-1].windowTitle() == "Compare: ^GDAXI, D.DE"


def test_export_uses_the_selection_of_the_window_asked(window, monkeypatch, tmp_path):
    """The export dialog is given that window's selection and the outcome is said there."""
    asked = []

    class Dialog:
        """Accept at once and export what was selected."""

        Accepted = 1

        def __init__(self, selected, over):
            asked.append((selected, over))

        def exec(self):
            return self.Accepted

        def symbols(self):
            return asked[-1][0]

    monkeypatch.setattr(main_window, "ExportDialog", Dialog)
    monkeypatch.setattr(main_window.QFileDialog, "getSaveFileName",
                        lambda *args: (str(tmp_path / "prices.csv"), ""))
    dax = window.show_index(1)
    dax.table.selectRow(1)
    dax.export_button.click()
    assert asked == [(["D.DE"], dax)]
    assert "no stored prices" in dax.export_note.text()


def test_esc_closes_and_returns_to_the_index_in_the_list(window):
    """The focus goes back to the button that opened the window."""
    window.index_screen.buttons[1].setFocus()
    window.index_screen.buttons[1].click()
    dax = window.index_windows[1]
    QApplication.processEvents()
    QTest.keyClick(dax.table, Qt.Key_Escape)
    QApplication.processEvents()
    assert not window.index_windows
    assert window.index_screen.buttons[1].hasFocus()


def test_one_download_at_a_time_and_every_window_gets_the_new_prices(window, repo):
    """A second request is told so; all windows reload when the download ends."""
    aex, dax = window.show_index(0), window.show_index(1)
    window._running = True
    dax.update_button.click()
    assert dax.banner.text() == DOWNLOAD_RUNNING and dax.banner.isVisible()
    window._running = False
    repo.upsert_prices([row(s, 30, 20.0) for s in (*AEX, *DAX)])
    aex.update_button.click()
    window._dialog.wait()
    for _ in range(100):
        if not window.update_running:
            break
        QTest.qWait(10)
    for overview in (aex, dax):
        assert overview.as_of_label.text().startswith("Data as of 2026-12-30")


def test_closing_the_main_window_closes_everything(window):
    """No window is left behind, so the app ends."""
    dax = window.show_index(1)
    dax.table.opened.emit(dax.table.shown_entries()[0])
    aex = window.show_index(0)
    opened = [window, aex, dax, window.charts[-1]]
    assert all(w.isVisible() for w in opened)
    window.close()
    assert not any(w.isVisible() for w in opened)


def test_unticking_use_closes_its_window(window):
    """The other window stays, and the focus is left where it is."""
    window.show_index(0)
    window.show_index(1)
    window.index_screen.use_boxes[1].setChecked(False)
    QApplication.processEvents()
    assert list(window.index_windows) == [0]
