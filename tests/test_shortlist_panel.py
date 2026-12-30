"""Tests for the shortlist in a panel at the right of the start page that folds sideways."""

import os
from datetime import date

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.repository import Instrument, PriceRepository, PriceRow  # noqa: E402
from aexapp.settings import Settings  # noqa: E402
from aexapp.ui.main_window import (  # noqa: E402
    START_COLUMNS,
    FoldChoice,
    IndexOverview,
    MainWindow,
    WatchlistChoice,
)
from aexapp.ui.watchlist_model import COLUMNS  # noqa: E402
from aexapp.watchlist import build_watchlist, list_choices  # noqa: E402

NAMES = ["ASML Holding", "Ahold Delhaize", "Koninklijke KPN", "Shell"]


@pytest.fixture(scope="module")
def qapp():
    """Provide the one Qt application."""
    return QApplication.instance() or QApplication([])


@pytest.fixture
def repo(tmp_path):
    """Provide a repository with an index, four stocks and two days of prices."""
    repository = PriceRepository.at_path(tmp_path / "panel.db")
    repository.upsert_instruments(
        [Instrument("^AEX", "AEX Index", "index"),
         *(Instrument(f"S{n}.AS", name, "stock") for n, name in enumerate(NAMES))])
    repository.upsert_prices([
        PriceRow(s, date(2026, 12, day), 900, 950, 880, price, price, 10)
        for s in ["^AEX", *(f"S{n}.AS" for n in range(len(NAMES)))]
        for day, price in ((28, 900.0), (29, 1234.5))])
    yield repository
    repository.close()


def make_window(repo, settings, shortlist=None, save=None, load_prices=None):
    """Build a window wired like the app, at 1300 by 640.

    :param repo: Where the made-up prices are.
    :param settings: Remembers whether the panel is folded.
    :param shortlist: The stocks on the shortlist; all four when not given.
    :param save: Replaces saving the fold.
    :param load_prices: Enables charts and comparison.
    """
    chosen = [f"S{n}.AS" for n in range(len(NAMES))] if shortlist is None else shortlist
    window = MainWindow(
        lambda: build_watchlist(repo, chosen),
        indexes=[IndexOverview("AEX", lambda: build_watchlist(repo))],
        watchlist_choice=WatchlistChoice(
            choices=lambda: list_choices(repo), current=lambda: chosen,
            save=lambda symbols: True),
        fold_choice=FoldChoice(lambda: settings.shortlist_folded,
                               save or settings.set_shortlist_folded),
        load_prices=load_prices, today=lambda: date(2026, 12, 29))
    window.resize(1300, 640)
    window.reload()
    window.show()
    window.activateWindow()
    QApplication.processEvents()
    return window


def left(window, widget):
    """Return where a widget starts, counted from the left of the window."""
    return widget.mapTo(window, QPoint(0, 0)).x()


def wait_for_the_fold(window):
    """Let the panel finish moving."""
    for _ in range(100):
        if not window.side.folding:
            break
        QTest.qWait(20)
    QApplication.processEvents()


@pytest.mark.parametrize("points", [1.0, 1.5])
def test_the_panel_is_at_the_right_and_readable(qapp, repo, tmp_path, points):
    """Logo left, shortlist right, four whole columns, also with the larger font."""
    before = qapp.font()
    larger = qapp.font()
    larger.setPointSizeF(before.pointSizeF() * points)
    qapp.setFont(larger)
    try:
        window = make_window(repo, Settings(tmp_path / "settings.json"))
        table = window.table
        assert window.width() == 1300 and window.height() == 640
        logo = window.start_page.logo
        assert left(window, logo) + logo.pixmap().width() <= left(window, window.side)
        assert left(window, window.side) + window.side.width() > 1270
        shown = [c for c in range(len(COLUMNS)) if not table.isColumnHidden(c)]
        assert [COLUMNS[c] for c in shown] == list(START_COLUMNS)
        assert table.horizontalScrollBar().maximum() == 0
        metrics = table.fontMetrics()
        for column in shown:
            widest = max(metrics.horizontalAdvance(str(window.proxy.index(r, column).data() or ""))
                         for r in range(window.proxy.rowCount()))
            assert table.columnWidth(column) > widest, COLUMNS[column]
        window.close()
    finally:
        qapp.setFont(before)


def test_folding_leaves_a_strip_and_gives_the_width_away(qapp, repo, tmp_path):
    """The panel moves to a narrow strip with its name, and back."""
    settings = Settings(tmp_path / "settings.json")
    window = make_window(repo, settings)
    side, page = window.side, window.start_page
    wide, narrow_page = side.width(), page.width()
    assert side.handle.accessibleName() == "Fold away my shortlist"
    side.handle.click()
    assert side.folding
    wait_for_the_fold(window)
    assert not window.table.isVisible() and side.handle.isVisible()
    assert side.width() == side.handle.width() < 60
    assert page.width() > narrow_page + wide - 80
    assert "My shortlist" in side.handle.words
    assert side.handle.accessibleName() == "Show my shortlist"
    assert not window.compare_button.isVisible() and settings.shortlist_folded
    side.handle.click()
    wait_for_the_fold(window)
    assert window.table.isVisible() and side.width() == wide and not settings.shortlist_folded
    window.close()


def test_folded_is_remembered_and_the_keyboard_unfolds(qapp, repo, tmp_path):
    """The next start is folded; Enter or Space on the strip shows the list."""
    settings = Settings(tmp_path / "settings.json")
    assert settings.shortlist_folded is False
    settings.set_shortlist_folded(True)
    window = make_window(repo, Settings(settings.path))
    assert not window.table.isVisible() and window.side.folded
    window.side.handle.setFocus()
    QTest.keyClick(window.side.handle, Qt.Key_Return)
    wait_for_the_fold(window)
    assert window.table.isVisible()
    QTest.keyClick(window.side.handle, Qt.Key_Space)
    wait_for_the_fold(window)
    assert not window.table.isVisible()
    window.close()


def test_the_indices_have_the_whole_width_and_no_strip(qapp, repo, tmp_path):
    """Folded or not, the other pages are as before."""
    settings = Settings(tmp_path / "settings.json")
    settings.set_shortlist_folded(True)
    window = make_window(repo, settings)
    for show in (window.show_indices, lambda: window.show_index(0)):
        show()
        QApplication.processEvents()
        assert not window.side.handle.isVisible() and not window.start_page.isVisible()
        assert window.side.width() > 1250
    assert window.table.isVisible()
    window.show_start_page()
    QApplication.processEvents()
    assert window.side.handle.isVisible() and not window.table.isVisible()
    window.close()


def test_folding_drops_the_selection_and_comparing_works_after(qapp, repo, tmp_path):
    """Nothing hidden stays selected; in the panel rows compare as before."""
    window = make_window(repo, Settings(tmp_path / "settings.json"),
                         load_prices=lambda symbol: repo.get_prices([symbol]))
    window.table.selectRow(0)
    assert window.compare_button.isEnabled()
    window.side.handle.click()
    wait_for_the_fold(window)
    assert window.selected_symbols() == []
    window.side.handle.click()
    wait_for_the_fold(window)
    window.table.selectRow(1)
    window.compare_button.click()
    assert len(window.charts) == 1
    window.charts[0].close()
    window.close()


def test_an_empty_shortlist_asks_in_the_panel(qapp, repo, tmp_path):
    """The words and the button are inside the panel at the right."""
    window = make_window(repo, Settings(tmp_path / "settings.json"), shortlist=[])
    assert window.choose_button.isVisible()
    assert left(window, window.choose_button) >= left(window, window.side)
    window.close()


def test_a_fold_that_cannot_be_saved_is_said_in_plain_words(qapp, repo, tmp_path):
    """The banner warns; the panel still folds."""
    window = make_window(repo, Settings(tmp_path / "settings.json"), save=lambda folded: False)
    window.side.handle.click()
    wait_for_the_fold(window)
    assert window.side.folded and "could not be saved" in window.banner.text()
    window.close()
