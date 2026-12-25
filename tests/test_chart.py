"""Tests for the chart data and the chart window (offscreen Qt)."""

import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import Bars, to_timestamp  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import CandlestickItem, ChartWindow  # noqa: E402
from aexapp.ui.main_window import MainWindow  # noqa: E402
from aexapp.watchlist import WatchlistEntry  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def make_rows(n=30, volume=1000):
    """Build ``n`` consecutive daily rows rising by 1 per day."""
    start = date(2026, 1, 5)
    return [
        PriceRow("A.AS", start + timedelta(days=i), 10 + i, 12 + i, 9 + i, 11 + i, 11 + i, volume)
        for i in range(n)
    ]


def test_bars_from_rows_sorts_and_converts():
    """Rows come out oldest first as numpy arrays; missing volume becomes 0."""
    rows = list(reversed(make_rows(3)))
    rows[0] = PriceRow("A.AS", rows[0].date, 1, 2, 0.5, 1.5, 1.5, None)
    bars = Bars.from_rows(rows)
    assert len(bars) == 3
    assert bars.dates[0] < bars.dates[-1]
    assert bars.volume[-1] == 0 and bars.volume[0] == 1000
    assert bars.x[0] == to_timestamp(bars.dates[0])


def test_nearest_picks_closest_bar_and_clamps():
    """Mouse positions map to the nearest bar, also outside the data."""
    bars = Bars.from_rows(make_rows(5))
    assert bars.nearest(bars.x[2] + 1000) == 2
    assert bars.nearest(bars.x[2] + 80000) == 3
    assert bars.nearest(bars.x[0] - 10**7) == 0
    assert bars.nearest(bars.x[-1] + 10**7) == 4
    assert Bars.from_rows([]).nearest(1.0) is None


def test_describe_shows_date_ohlc_change_and_volume():
    """The hover text has everything the story asks for."""
    bars = Bars.from_rows(make_rows(3))
    text = bars.describe(1)
    assert "2026-01-06" in text
    assert "O 11.00" in text and "H 13.00" in text and "L 10.00" in text and "C 12.00" in text
    assert "▲ +9.09%" in text
    assert "Vol 1,000" in text
    assert "Vol -" in Bars.from_rows(make_rows(2, volume=0)).describe(0)


def test_describe_first_bar_has_no_change():
    """The first bar has nothing to compare with."""
    assert "%" not in Bars.from_rows(make_rows(3)).describe(0)


def test_chart_window_draws_candles_and_volume(qapp):
    """Candles and volume bars are added; the read-out starts on the latest bar."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    assert any(isinstance(i, CandlestickItem) for i in window.price_plot.items)
    assert len(window.volume_plot.items) >= 1
    assert "2026-02-03" in window.readout.text()
    assert window.windowTitle() == "Alpha (A.AS)"


def test_chart_window_hover_updates_readout(qapp):
    """Showing a bar puts its date, OHLC and volume in the read-out."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.show_bar(0)
    assert "2026-01-05" in window.readout.text()
    assert "Vol 1,000" in window.readout.text()


def test_chart_window_full_history_is_fast_enough(qapp):
    """Ten thousand bars (the longest history) build in well under a few seconds."""
    import time

    rows = make_rows(10000)
    t = time.perf_counter()
    window = ChartWindow("A.AS", "Alpha", rows)
    assert time.perf_counter() - t < 5
    window.show_range(window.bars.x[0], window.bars.x[-1])  # zoom out to everything


def test_chart_window_index_without_volume(qapp):
    """An instrument without volume (the index) still charts."""
    window = ChartWindow("^AEX", "AEX Index", make_rows(10, volume=0))
    assert "Vol -" in window.readout.text()


def test_chart_window_without_data_says_so(qapp):
    """No stored prices give a message, not an error."""
    window = ChartWindow("A.AS", "Alpha", [])
    assert window.readout.text() == "No data stored for A.AS."


def test_double_click_opens_chart_of_that_row(qapp):
    """Double-clicking a watchlist row opens a chart for its symbol."""
    entries = [
        WatchlistEntry("B.AS", "Beta", 20.0, -2.0, date(2026, 12, 22)),
        WatchlistEntry("A.AS", "Alpha", 5.0, 3.0, date(2026, 12, 21)),
    ]
    asked = []

    def load(symbol):
        asked.append(symbol)
        return make_rows()

    window = MainWindow(lambda: entries, load_prices=load)
    window.reload()
    window.table.sortByColumn(1, __import__("PySide6.QtCore").QtCore.Qt.AscendingOrder)
    window.table.doubleClicked.emit(window.proxy.index(0, 0))
    assert asked == ["A.AS"]  # sorted by symbol: first row is A.AS
    assert len(window.charts) == 1
    assert window.charts[0].windowTitle() == "Alpha (A.AS)"


def test_double_click_without_loader_does_nothing(qapp):
    """Without a price loader the table ignores double-clicks."""
    entries = [WatchlistEntry("A.AS", "Alpha", 5.0, 3.0, date(2026, 12, 21))]
    window = MainWindow(lambda: entries)
    window.reload()
    window.table.doubleClicked.emit(window.proxy.index(0, 0))
    assert window.charts == []
