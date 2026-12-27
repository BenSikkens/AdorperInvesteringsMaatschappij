"""Tests for the watchlist data and the table model/window (offscreen Qt)."""

import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEventLoop, QRect, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication, QStyleOptionViewItem, QTableView  # noqa: E402

from aexapp.refresh import RefreshResult, Status  # noqa: E402
from aexapp.repository import Instrument, PriceRepository, PriceRow  # noqa: E402
from aexapp.ui.main_window import MainWindow  # noqa: E402
from aexapp.ui.watchlist_model import (  # noqa: E402
    SORT_ROLE,
    SparklineDelegate,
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
    """The model shows name, symbol, last close, change, trend, the 52-week range and date."""
    model = WatchlistModel(entries())
    assert [model.headerData(i, Qt.Horizontal) for i in range(13)] == [
        "Name", "Symbol", "Last close", "Change", "Trend",
        "52w high", "52w low", "Drawdown", "vs AEX 1M", "vs AEX 3M", "vs AEX 1Y", "Signal", "Date"]
    row = [model.index(0, c).data() for c in range(13)]
    assert row == ["Beta", "B.AS", "20.00", "▼ -2.00%", "", "-", "-", "-", "-", "-", "-", "",
                   "2026-12-22"]
    assert model.index(2, 2).data() == "-"
    assert model.index(2, 12).data() == "no data"


@pytest.mark.parametrize("column, order, expected", [
    (2, Qt.AscendingOrder, ["A.AS", "B.AS", "N.AS"]),
    (2, Qt.DescendingOrder, ["B.AS", "A.AS", "N.AS"]),
    (3, Qt.DescendingOrder, ["A.AS", "B.AS", "N.AS"]),
    (0, Qt.AscendingOrder, ["A.AS", "B.AS", "N.AS"]),  # case-insensitive names
    (12, Qt.AscendingOrder, ["A.AS", "B.AS", "N.AS"]),
])
def test_sorting_is_numeric_and_empty_cells_stay_last(qapp, column, order, expected):
    """Sorting uses raw values and keeps empty cells at the bottom both ways."""
    proxy = WatchlistSortProxy()
    proxy.setSourceModel(WatchlistModel(entries()))
    proxy.setSortRole(SORT_ROLE)
    proxy.sort(column, order)
    assert [proxy.index(r, 1).data() for r in range(3)] == expected


def test_build_watchlist_collects_a_trend_of_recent_closes(repo):
    """Each entry carries its recent closes, oldest first, and ignores older ones."""
    repo.upsert_prices(
        [price("ASML.AS", date(2026, 12, 1) + timedelta(days=i), 10.0 + i) for i in range(3)]
        + [price("ASML.AS", date(2026, 6, 1), 99.0)]  # far outside the sparkline period
    )
    entry = {e.symbol: e for e in build_watchlist(repo)}["ASML.AS"]
    assert entry.trend == (10.0, 11.0, 12.0, 1000.0, 990.0)


def test_trend_text_and_sorting(qapp):
    """The tooltip states the direction in words; the column sorts by that change."""
    rising = WatchlistEntry("U.AS", "Up", 12.0, 1.0, date(2026, 12, 22), (10.0, 11.0, 12.0))
    falling = WatchlistEntry("D.AS", "Down", 8.0, -1.0, date(2026, 12, 22), (10.0, 9.0, 8.0))
    nothing = WatchlistEntry("N.AS", "None", None, None, None)
    model = WatchlistModel([rising, falling, nothing])
    assert model.index(0, 4).data(Qt.ToolTipRole) == "Last 3 closes: ▲ +20.00%"
    assert model.index(1, 4).data(Qt.ToolTipRole) == "Last 3 closes: ▼ -20.00%"
    assert "Not enough" in model.index(2, 4).data(Qt.ToolTipRole)
    proxy = WatchlistSortProxy()
    proxy.setSourceModel(model)
    proxy.setSortRole(SORT_ROLE)
    proxy.sort(4, Qt.AscendingOrder)
    assert [proxy.index(r, 1).data() for r in range(3)] == ["D.AS", "U.AS", "N.AS"]


def _painted_pixels(trend):
    """Paint a sparkline cell into an image and count the non-white pixels."""
    model = WatchlistModel([WatchlistEntry("A.AS", "A", 1.0, 0.0, date(2026, 12, 22), trend)])
    view = QTableView()
    view.setModel(model)
    delegate = SparklineDelegate(view)
    image = QImage(120, 30, QImage.Format_RGB32)
    image.fill(Qt.white)
    option = QStyleOptionViewItem()
    option.rect = QRect(0, 0, 120, 30)
    option.widget = view
    painter = QPainter(image)
    delegate.paint(painter, option, model.index(0, 4))
    painter.end()
    return sum(
        image.pixelColor(x, y) != QColor("white") for x in range(120) for y in range(30)
    )


def test_sparkline_delegate_draws_only_when_there_is_a_trend(qapp):
    """A trend is painted as a line; fewer than two closes leave the cell empty."""
    assert _painted_pixels((10.0, 12.0, 11.0, 14.0)) > 50
    assert _painted_pixels((10.0, 10.0, 10.0)) > 50  # flat line is still drawn
    assert _painted_pixels((10.0,)) == 0
    assert _painted_pixels(()) == 0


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

    window = MainWindow(load, lambda progress, cancel: result)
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
    def boom(progress, cancel):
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


# --- choosing what to watch (task 15) ---------------------------------------

from PySide6.QtWidgets import QDialog  # noqa: E402

from aexapp.settings import Settings  # noqa: E402
from aexapp.ui.main_window import WatchlistChoice  # noqa: E402
from aexapp.ui.watchlist_dialog import WatchlistDialog  # noqa: E402
from aexapp.watchlist import list_choices  # noqa: E402


def test_list_choices_puts_index_first_then_names(repo):
    """Every instrument is offered, the index first and the rest by name."""
    assert list_choices(repo) == [
        ("^AEX", "AEX Index"), ("ASML.AS", "ASML Holding"), ("EMPTY.AS", "No Prices")]


def test_dialog_starts_with_everything_checked_or_the_saved_selection(qapp):
    """No saved choice checks all; a saved choice checks only those."""
    choices = [("A.AS", "Alpha"), ("B.AS", "Beta"), ("C.AS", "Gamma")]
    assert WatchlistDialog(choices, None).selected_symbols() == ["A.AS", "B.AS", "C.AS"]
    assert WatchlistDialog(choices, ["B.AS"]).selected_symbols() == ["B.AS"]
    assert WatchlistDialog(choices, []).selected_symbols() == []


def test_dialog_select_all_and_none_buttons(qapp):
    """The helper buttons check or uncheck everything."""
    from PySide6.QtWidgets import QPushButton

    dialog = WatchlistDialog([("A.AS", "Alpha"), ("B.AS", "Beta")], ["A.AS"])
    buttons = {b.text(): b for b in dialog.findChildren(QPushButton)}
    buttons["Select all"].click()
    assert dialog.selected_symbols() == ["A.AS", "B.AS"]
    buttons["Select none"].click()
    assert dialog.selected_symbols() == []


class FakeStore:
    """A stand-in for the settings: remembers the saved selection."""

    def __init__(self, saved=None, ok=True):
        """Start with an optional saved selection; ``ok`` False makes saving fail."""
        self.saved, self.ok, self.saves = saved, ok, []

    def choice(self):
        """Return the :class:`WatchlistChoice` backed by this store."""
        def save(symbols):
            self.saves.append(symbols)
            self.saved = symbols
            return self.ok

        return WatchlistChoice(
            choices=lambda: [("A.AS", "Alpha"), ("B.AS", "Beta"), ("N.AS", "None")],
            current=lambda: self.saved,
            save=save,
        )


def tick(monkeypatch, symbols, accept=True):
    """Make the dialog tick exactly ``symbols`` and close with OK (or Cancel)."""
    def fake_exec(self):
        for i in range(self.list.count()):
            item = self.list.item(i)
            item.setCheckState(
                Qt.Checked if item.data(Qt.UserRole) in symbols else Qt.Unchecked)
        return QDialog.Accepted if accept else QDialog.Rejected

    monkeypatch.setattr(WatchlistDialog, "exec", fake_exec)


def shown_symbols(window):
    """Symbols currently in the table, in row order."""
    return [window.proxy.index(r, 1).data() for r in range(window.proxy.rowCount())]


def window_for(store, qapp):
    """A window whose rows follow the store's selection."""
    everything = {e.symbol: e for e in entries()}

    def load():
        chosen = store.saved if store.saved is not None else list(everything)
        return [everything[s] for s in chosen if s in everything]

    window = MainWindow(load, watchlist_choice=store.choice())
    window.reload()
    return window


def test_edit_watchlist_saves_and_updates_the_table(qapp, monkeypatch):
    """Choosing two instruments saves them and shows only those rows."""
    store = FakeStore()
    window = window_for(store, qapp)
    assert shown_symbols(window) == ["B.AS", "A.AS", "N.AS"]
    tick(monkeypatch, {"A.AS", "B.AS"})
    window.edit_watchlist()
    assert store.saves == [["A.AS", "B.AS"]]
    assert shown_symbols(window) == ["A.AS", "B.AS"]
    assert window.banner.isHidden()


def test_edit_watchlist_cancel_changes_nothing(qapp, monkeypatch):
    """Cancelling the dialog saves nothing."""
    store = FakeStore()
    window = window_for(store, qapp)
    tick(monkeypatch, {"A.AS"}, accept=False)
    window.edit_watchlist()
    assert store.saves == [] and len(shown_symbols(window)) == 3


def test_edit_watchlist_save_failure_is_reported(qapp, monkeypatch):
    """If the choice cannot be stored the user is told, and it still applies for now."""
    store = FakeStore(ok=False)
    window = window_for(store, qapp)
    tick(monkeypatch, {"A.AS"})
    window.edit_watchlist()
    assert not window.banner.isHidden()
    assert "could not be saved" in window.banner.text()
    assert shown_symbols(window) == ["A.AS"]


def test_empty_watchlist_explains_itself(qapp, monkeypatch):
    """Choosing nothing gives a message that says how to add instruments."""
    store = FakeStore()
    window = window_for(store, qapp)
    tick(monkeypatch, set())
    window.edit_watchlist()
    assert window.proxy.rowCount() == 0
    assert "watchlist is empty" in window.as_of_label.text()


def test_edit_button_hidden_without_a_choice_store(qapp):
    """Without a store there is nothing to edit."""
    window = MainWindow(entries)
    window.show()
    assert not window.edit_button.isVisible()
    window.edit_watchlist()  # does nothing, no error


def test_selection_survives_a_restart(repo, tmp_path):
    """A saved selection is read back by a new Settings and applied to the table data."""
    path = tmp_path / "settings.json"
    assert Settings(path).set_watchlist(["ASML.AS", "^AEX"])
    restored = Settings(path).watchlist  # a "next start"
    assert restored == ["ASML.AS", "^AEX"]
    assert [e.symbol for e in build_watchlist(repo, restored)] == ["ASML.AS", "^AEX"]
