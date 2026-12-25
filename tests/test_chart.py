"""Tests for the chart data and the chart window (offscreen Qt)."""

import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import Bars, range_start, rebase, to_timestamp  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import CandlestickItem, ChartWindow  # noqa: E402
from aexapp.ui.compare_window import CompareWindow  # noqa: E402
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


def rows_for(symbol, start, closes):
    """Build rows for ``symbol`` on consecutive days starting at ``start``."""
    return [PriceRow(symbol, start + timedelta(days=i), c, c, c, c, c, 1)
            for i, c in enumerate(closes)]


def test_rebase_starts_all_lines_at_100_on_the_same_day():
    """Every line is 100 on the first day all instruments have a close."""
    a = Bars.from_rows(rows_for("A", date(2026, 1, 1), [10, 11, 12, 13]))
    b = Bars.from_rows(rows_for("B", date(2026, 1, 3), [50, 55, 60]))  # starts later
    lines = rebase({"A": a, "B": b})
    assert [line.symbol for line in lines] == ["A", "B"]
    assert all(line.dates[0] == date(2026, 1, 3) for line in lines)
    assert all(line.values[0] == pytest.approx(100.0) for line in lines)
    assert lines[0].values[-1] == pytest.approx(13 / 12 * 100)
    assert lines[1].values[-1] == pytest.approx(120.0)


def test_rebase_skips_days_missing_in_one_series():
    """A day missing from one instrument cannot be the base day."""
    a = rows_for("A", date(2026, 1, 1), [10, 11, 12])
    b = [r for r in rows_for("B", date(2026, 1, 1), [5, 6, 7]) if r.date != date(2026, 1, 1)]
    lines = rebase({"A": Bars.from_rows(a), "B": Bars.from_rows(b)})
    assert lines[0].dates[0] == date(2026, 1, 2)


def test_rebase_respects_start_and_handles_empty_cases():
    """The base day is not before ``start``; no overlap or no data gives no lines."""
    a = Bars.from_rows(rows_for("A", date(2026, 1, 1), [10, 11, 12, 13]))
    b = Bars.from_rows(rows_for("B", date(2026, 1, 1), [1, 2, 3, 4]))
    lines = rebase({"A": a, "B": b}, start=date(2026, 1, 3))
    assert lines[0].dates[0] == date(2026, 1, 3)
    assert lines[0].values[0] == pytest.approx(100.0)
    assert rebase({}) == []
    assert rebase({"A": a, "B": Bars.from_rows([])}) == []
    later = Bars.from_rows(rows_for("B", date(2027, 1, 1), [1, 2]))
    assert rebase({"A": a, "B": later}) == []


def compare_series(n=400):
    """Rows for the AEX and two stocks."""
    day = date(2025, 1, 1)
    return [
        ("^AEX", "AEX Index", rows_for("^AEX", day, [100 + i * 0.1 for i in range(n)])),
        ("A.AS", "Alpha", rows_for("A.AS", day, [10 + i * 0.05 for i in range(n)])),
        ("B.AS", "Beta", rows_for("B.AS", day, [20 - i * 0.01 for i in range(n)])),
    ]


def test_compare_window_draws_one_line_per_instrument_with_legend(qapp):
    """All lines start at 100 on one date and the legend names each of them."""
    window = CompareWindow(compare_series())
    assert [line.symbol for line in window.lines] == ["^AEX", "A.AS", "B.AS"]
    assert all(line.values[0] == pytest.approx(100.0) for line in window.lines)
    assert len({line.dates[0] for line in window.lines}) == 1
    names = [label.text for _, label in window.legend.items]
    assert names == ["^AEX", "A.AS", "B.AS"]
    assert "A.AS" in window.readout.text() and "^AEX" in window.readout.text()


def test_compare_window_range_buttons_rebase_again(qapp):
    """Choosing a shorter range starts the lines at 100 on a later day."""
    window = CompareWindow(compare_series())
    year_start = window.lines[0].dates[0]
    window.range_buttons["1M"].click()
    month_start = window.lines[0].dates[0]
    assert month_start > year_start
    assert all(line.values[0] == pytest.approx(100.0) for line in window.lines)
    assert window.range_buttons["1M"].isChecked()


def test_compare_window_reports_instruments_without_data(qapp):
    """An instrument with no stored prices is named instead of failing."""
    series = compare_series()
    series[0] = ("^AEX", "AEX Index", [])
    window = CompareWindow(series)
    assert window.missing == ["^AEX"]
    assert "No stored data for ^AEX" in window.readout.text() or window.lines
    series2 = [("^AEX", "AEX Index", []), ("A.AS", "Alpha", [])]
    assert "nothing to compare" in CompareWindow(series2).readout.text()


def test_compare_button_enabled_only_with_a_stock_selected(qapp):
    """The button needs at least one selected row other than the AEX."""
    entries = [
        WatchlistEntry("^AEX", "AEX Index", 1.0, 0.1, date(2026, 12, 22)),
        WatchlistEntry("A.AS", "Alpha", 5.0, 3.0, date(2026, 12, 21)),
        WatchlistEntry("B.AS", "Beta", 7.0, 1.0, date(2026, 12, 21)),
    ]
    window = MainWindow(lambda: entries, load_prices=lambda s: make_rows())
    window.reload()
    assert not window.compare_button.isEnabled()
    window.table.selectRow(0)  # ^AEX only
    assert not window.compare_button.isEnabled()
    window.table.selectRow(1)
    assert window.compare_button.isEnabled()


def test_compare_selected_opens_one_window_with_the_aex(qapp):
    """Selecting two stocks and comparing opens a single window that includes the AEX."""
    entries = [
        WatchlistEntry("^AEX", "AEX Index", 1.0, 0.1, date(2026, 12, 22)),
        WatchlistEntry("A.AS", "Alpha", 5.0, 3.0, date(2026, 12, 21)),
        WatchlistEntry("B.AS", "Beta", 7.0, 1.0, date(2026, 12, 21)),
    ]
    asked = []

    def load(symbol):
        asked.append(symbol)
        return make_rows(400)

    window = MainWindow(lambda: entries, load_prices=load)
    window.reload()
    window.table.selectAll()
    assert window.selected_symbols() == ["^AEX", "A.AS", "B.AS"]
    window.compare_button.click()
    assert asked == ["^AEX", "A.AS", "B.AS"]
    assert len(window.charts) == 1
    assert [line.symbol for line in window.charts[0].lines] == ["^AEX", "A.AS", "B.AS"]
