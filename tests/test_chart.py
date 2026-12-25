"""Tests for the chart data and the chart window (offscreen Qt)."""

import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import Bars, range_start, to_timestamp  # noqa: E402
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


@pytest.mark.parametrize("last, label, expected", [
    (date(2026, 12, 24), "1M", date(2026, 11, 24)),
    (date(2026, 12, 24), "6M", date(2026, 6, 24)),
    (date(2026, 12, 24), "1Y", date(2025, 12, 24)),
    (date(2026, 12, 24), "5Y", date(2021, 12, 24)),
    (date(2026, 3, 31), "1M", date(2026, 2, 28)),  # shorter month: last valid day
    (date(2026, 1, 15), "3M", date(2025, 10, 15)),  # across a year boundary
    (date(2024, 3, 31), "1M", date(2024, 2, 29)),  # leap year
    (date(2026, 12, 24), "Max", None),
])
def test_range_start(last, label, expected):
    """Ranges count calendar months back from the last day."""
    assert range_start(last, label) == expected


def test_range_start_unknown_label():
    """An unknown range is an error, not a silent default."""
    with pytest.raises(KeyError):
        range_start(date(2026, 1, 1), "2Y")


def test_x_range_is_limited_to_history():
    """A range longer than the history shows everything; Max does too."""
    bars = Bars.from_rows(make_rows(10))
    assert bars.x_range("5Y") == bars.x_range("Max")
    left, right = bars.x_range("1M")
    assert left == bars.x[0] - 86400 and right == bars.x[-1] + 86400


def test_x_range_short_window_starts_inside_history():
    """With a long history 1M starts about a month before the last day."""
    bars = Bars.from_rows(make_rows(400))
    left, right = bars.x_range("1M")
    assert 28 * 86400 <= right - left <= 33 * 86400


def test_range_buttons_set_the_view(qapp):
    """Clicking a range button zooms the chart and marks the button."""
    window = ChartWindow("A.AS", "Alpha", make_rows(400))
    assert window.range_buttons["1Y"].isChecked()  # default
    window.range_buttons["1M"].click()
    left, right = window.price_plot.viewRange()[0]
    assert 28 * 86400 <= right - left <= 33 * 86400
    assert window.range_buttons["1M"].isChecked() and not window.range_buttons["1Y"].isChecked()
    window.range_buttons["Max"].click()
    left, right = window.price_plot.viewRange()[0]
    assert left <= window.bars.x[0] and right >= window.bars.x[-1]


def test_manual_zoom_clears_the_selected_range(qapp):
    """After the user zooms by hand no range button stays selected."""
    window = ChartWindow("A.AS", "Alpha", make_rows(400))
    window.show_range(window.bars.x[10], window.bars.x[50])
    assert all(not b.isChecked() for b in window.range_buttons.values())
    window.range_buttons["6M"].click()
    assert window.range_buttons["6M"].isChecked()
