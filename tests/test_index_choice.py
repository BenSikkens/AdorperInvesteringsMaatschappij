"""Tests for choosing which indexes are used: the rule, the setting and the window."""

import os
from datetime import date

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

from aexapp.download import not_offered  # noqa: E402
from aexapp.repository import Instrument, PriceRepository, PriceRow  # noqa: E402
from aexapp.settings import Settings  # noqa: E402
from aexapp.ui import main_window  # noqa: E402
from aexapp.ui.main_window import (  # noqa: E402
    INDICES,
    DownloadChoice,
    IndexChoice,
    IndexOverview,
    MainWindow,
    WatchlistChoice,
)
from aexapp.watchlist import build_watchlist, index_members, list_choices  # noqa: E402

INSTRUMENTS = [
    Instrument("^AEX", "AEX Index", "index"),
    Instrument("^GDAXI", "DAX Index", "index"),
    Instrument("A.AS", "Alpha", "stock", member_of=("^AEX",)),
    Instrument("BOTH", "Both", "stock", member_of=("^AEX", "^GDAXI")),
    Instrument("D.DE", "Delta", "stock", member_of=("^GDAXI",)),
    Instrument("E.DE", "Echo", "stock", member_of=("^GDAXI",)),
]
AEX = ["^AEX", "A.AS", "BOTH"]
DAX = ["^GDAXI", "BOTH", "D.DE", "E.DE"]


@pytest.fixture(scope="module")
def qapp():
    """Provide the one Qt application."""
    return QApplication.instance() or QApplication([])


@pytest.fixture
def repo(tmp_path):
    """Provide a repository with the instruments and a price for each."""
    repository = PriceRepository.at_path(tmp_path / "indices.db")
    repository.upsert_instruments(INSTRUMENTS)
    repository.upsert_prices(
        [PriceRow(i.symbol, date(2026, 12, 28), 1, 2, 0.5, 1.5, 1.5, 10) for i in INSTRUMENTS])
    yield repository
    repository.close()


def make_window(repo, settings, asked=None, shortlist=None, save=None):
    """Build a window wired like the app, with a download that only notes what was asked.

    :param repo: Where the made-up prices are.
    :param settings: Keeps both choices of the list of indices.
    :param asked: Gets the tickers of every download.
    :param shortlist: The stocks on the shortlist.
    :param save: Replaces saving the choice of indices.
    """
    def task(symbols):
        if asked is not None:
            asked.append(list(symbols))
        return lambda progress, cancel: None

    indexes = [
        IndexOverview(label, lambda symbols=symbols: build_watchlist(repo, symbols),
                      len(symbols) - 1, tuple(symbols))
        for label, symbols in index_members(INSTRUMENTS)
    ]
    window = MainWindow(
        lambda: build_watchlist(repo, shortlist or []),
        indexes=indexes,
        watchlist_choice=WatchlistChoice(
            choices=lambda: list_choices(repo), current=lambda: shortlist,
            save=lambda symbols: True),
        download_choice=DownloadChoice(
            task, lambda: settings.startup_skip, settings.set_startup_skip),
        index_choice=IndexChoice(
            lambda: settings.unused_indexes, save or settings.set_unused_indexes),
        today=lambda: date(2026, 12, 29))
    window.show()
    window.activateWindow()
    QApplication.processEvents()
    return window


def finish(window):
    """Wait for a started download to end."""
    if window.update_running:
        window._dialog.wait()
        while window.update_running:
            QApplication.processEvents()


def test_the_picker_leaves_out_only_what_no_used_index_or_shortlist_has():
    """A shared or chosen stock stays on offer."""
    indexes = {"^AEX": AEX, "^GDAXI": DAX}
    assert not_offered(indexes, set(), []) == set()
    assert not_offered(indexes, {"^GDAXI"}, []) == {"^GDAXI", "D.DE", "E.DE"}
    assert not_offered(indexes, {"^GDAXI"}, ["E.DE"]) == {"^GDAXI", "D.DE"}


def test_every_index_is_used_until_saved_otherwise(tmp_path):
    """The file keeps the choice; a wrong value uses everything."""
    path = tmp_path / "settings.json"
    assert Settings(path).unused_indexes == set()
    assert Settings(path).set_unused_indexes({"^GDAXI"})
    assert Settings(path).unused_indexes == {"^GDAXI"}
    path.write_text('{"unused_indexes": 1}', encoding="utf-8")
    assert Settings(path).unused_indexes == set()


def test_an_unused_index_cannot_be_opened_and_comes_back(qapp, repo, tmp_path):
    """Its row stays, the choice is remembered and its prices show again when ticked."""
    settings = Settings(tmp_path / "settings.json")
    window = make_window(repo, settings)
    screen = window.index_screen
    window.show_indices()
    assert all(box.isChecked() for box in screen.use_boxes)
    screen.use_boxes[1].setChecked(False)
    assert not screen.buttons[1].isEnabled() and not screen.boxes[1].isEnabled()
    assert screen.use_boxes[1].isVisible() and screen.buttons[0].isEnabled()
    assert screen.use_boxes[1].accessibleName() == "Use the DAX"
    window.close()

    again = make_window(repo, Settings(settings.path))
    screen = again.index_screen
    again.show_indices()
    assert not screen.use_boxes[1].isChecked() and not screen.buttons[1].isEnabled()
    screen.use_boxes[1].setChecked(True)
    screen.buttons[1].click()
    dax = again.index_windows[1]
    assert dax.windowTitle() == "DAX" and dax.table.proxy.rowCount() == len(DAX)
    assert not dax.missing_row.isVisible()
    again.close()


def test_an_unused_index_is_not_downloaded_but_the_shortlist_is(qapp, repo, tmp_path):
    """Startup and "Update now" on the start page leave it out, whatever its download box."""
    settings = Settings(tmp_path / "settings.json")
    settings.set_unused_indexes({"^GDAXI"})
    asked = []
    window = make_window(repo, settings, asked, ["D.DE"])
    window.start()
    finish(window)
    window.update_button.click()
    finish(window)
    assert asked == [[*AEX, "D.DE"]] * 2
    window.close()


def test_with_no_index_in_use_the_screen_says_so_and_the_rest_works(qapp, repo, tmp_path):
    """The shortlist is still shown and downloaded, and the keyboard can tick one again."""
    settings = Settings(tmp_path / "settings.json")
    asked = []
    window = make_window(repo, settings, asked, ["D.DE"])
    screen = window.index_screen
    window.show_indices()
    assert not screen.none_used.isVisible()
    for box in screen.use_boxes:
        box.setChecked(False)
    assert screen.none_used.isVisible()
    assert screen.none_used.text() == 'No index is in use. Tick "Use" to open or download one.'
    window.show_start_page()
    assert window.model.rowCount() == 1
    window.update_button.click()
    finish(window)
    assert asked == [["D.DE"]]
    window.show_indices()
    assert window.view == INDICES and window.focusWidget() is screen.use_boxes[0]
    QTest.keyClick(screen.use_boxes[0], Qt.Key_Space)
    assert screen.buttons[0].isEnabled() and not screen.none_used.isVisible()
    window.close()


def test_the_focus_skips_an_unused_index(qapp, repo, tmp_path):
    """Opening the list puts the focus on the first index that can be opened."""
    settings = Settings(tmp_path / "settings.json")
    settings.set_unused_indexes({"^AEX"})
    window = make_window(repo, settings)
    window.show_indices()
    assert window.focusWidget() is window.index_screen.buttons[1]
    window.close()


def test_the_picker_offers_the_used_indexes(qapp, repo, tmp_path, monkeypatch):
    """Stocks of an unused index are left out, except those already on the shortlist."""
    offered = []

    class Dialog(main_window.WatchlistDialog):
        """Note what is offered, and cancel."""

        def exec(self):
            """Read the list instead of showing it."""
            offered.extend(self.list.item(i).data(Qt.UserRole)
                           for i in range(self.list.count()))
            return QDialog.Rejected

    monkeypatch.setattr(main_window, "WatchlistDialog", Dialog)
    settings = Settings(tmp_path / "settings.json")
    settings.set_unused_indexes({"^GDAXI"})
    window = make_window(repo, settings, shortlist=["E.DE"])
    window.edit_watchlist()
    assert sorted(offered) == sorted([*AEX, "E.DE"])
    window.close()


def test_a_choice_that_cannot_be_saved_is_said_in_plain_words(qapp, repo, tmp_path):
    """The banner warns; the window stays usable."""
    window = make_window(repo, Settings(tmp_path / "settings.json"), save=lambda unused: False)
    window.index_screen.use_boxes[0].setChecked(False)
    assert "choice of indices could not be saved" in window.banner.text()
    window.close()
