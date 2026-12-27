"""Tests for the text that assistive technology reads from charts and sparklines (task 59)."""

import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QAccessible  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import Bars, chart_summary, keep_in_view  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402
from aexapp.ui.watchlist_model import WatchlistModel  # noqa: E402
from aexapp.watchlist import WatchlistEntry  # noqa: E402

DAY = 86400.0


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def make_rows(closes):
    """Build daily rows from closes.

    :param closes: Close per day, oldest first.
    :returns: The rows.
    """
    start = date(2026, 1, 1)
    return [PriceRow("A.AS", start + timedelta(days=i), c, c + 1, c - 1, c, c, 1000 + i)
            for i, c in enumerate(closes)]


def test_summary_names_last_close_direction_and_history():
    """The summary says the last close, its date, up or down, and how much history."""
    bars = Bars.from_rows(make_rows([100.0, 101.2]))
    assert chart_summary("ASML", bars) == (
        "ASML chart, last close 101.20 on 2026-01-02, up 1.20% on the day, 2 days of history")
    down = Bars.from_rows(make_rows([100.0, 98.0]))
    assert "down 2.00% on the day" in chart_summary("ASML", down)
    flat = Bars.from_rows(make_rows([100.0, 100.0]))
    assert "unchanged on the day" in chart_summary("ASML", flat)


def test_summary_of_one_day_and_of_no_data():
    """One day has no change to report; an empty chart says there is no data."""
    one = Bars.from_rows(make_rows([100.0]))
    assert chart_summary("ASML", one) == (
        "ASML chart, last close 100.00 on 2026-01-01, 1 days of history")
    assert chart_summary("ASML", Bars.from_rows([])) == "ASML chart, no data stored"


def test_keep_in_view_leaves_a_visible_day_and_moves_to_a_hidden_one():
    """A day inside the window changes nothing; one outside moves it, width kept."""
    window = (100 * DAY, 200 * DAY)
    assert keep_in_view(*window, 0.0, 400 * DAY, 150 * DAY) == window
    left, right = keep_in_view(*window, 0.0, 400 * DAY, 50 * DAY)
    assert left <= 50 * DAY <= right and right - left == pytest.approx(100 * DAY)
    left, right = keep_in_view(*window, 0.0, 400 * DAY, 300 * DAY)
    assert left <= 300 * DAY <= right and right - left == pytest.approx(100 * DAY)
    left, right = keep_in_view(*window, 0.0, 400 * DAY, 0.0)
    assert left == -DAY


def test_chart_exposes_its_summary_and_the_selected_day(qapp):
    """The chart's accessible name is the summary; the read-out is named with the day."""
    window = ChartWindow("A.AS", "Acme", make_rows([10.0 + i for i in range(60)]))
    iface = QAccessible.queryAccessibleInterface(window.glw)
    assert iface.text(QAccessible.Text.Name).startswith("Acme chart, last close 69.00")
    readout = QAccessible.queryAccessibleInterface(window.readout)
    name = readout.text(QAccessible.Text.Name)
    assert name.startswith("Selected day: 2026-03-01") and "C 69.00" in name and "Vol" in name
    window.close()


def test_shift_arrows_step_through_days_and_announce_them(qapp):
    """Shift+Left and Shift+Right change the selected day and the accessible name."""
    window = ChartWindow("A.AS", "Acme", make_rows([10.0 + i for i in range(60)]))
    window.show()
    window.glw.setFocus()
    QTest.keyClick(window.glw, Qt.Key_Left, Qt.ShiftModifier)
    assert "2026-02-28" in window.readout.accessibleName()
    assert "C 68.00" in window.readout.accessibleName()
    QTest.keyClick(window.glw, Qt.Key_Right, Qt.ShiftModifier)
    QTest.keyClick(window.glw, Qt.Key_Right, Qt.ShiftModifier)    # already the last day
    assert "2026-03-01" in window.readout.accessibleName()
    window.close()


def test_stepping_to_a_day_off_screen_moves_the_chart(qapp):
    """Walking back past the left edge scrolls the chart so the day is visible."""
    window = ChartWindow("A.AS", "Acme", make_rows([10.0 + i for i in range(400)]))
    window.select_range("1M")
    for _ in range(60):
        window.step_day(-1)
    left, right = window.price_plot.viewRange()[0]
    assert left <= window.bars.x[window._bar_index] <= right
    assert "1M" not in [k for k, b in window.range_buttons.items() if b.isChecked()]
    window.close()


def test_indicator_values_are_in_the_announced_text(qapp):
    """With the average and the RSI on, the selected day's name includes their values."""
    window = ChartWindow("A.AS", "Acme", make_rows([10.0 + (i % 7) for i in range(120)]))
    window.sma_check.setChecked(True)
    window.rsi_check.setChecked(True)
    window.step_day(-1)
    name = window.readout.accessibleName()
    assert "SMA 20" in name and "RSI 14" in name
    window.close()


def test_a_window_without_data_does_not_fail_when_stepping(qapp):
    """An empty chart ignores day steps and says there is no data."""
    window = ChartWindow("A.AS", "Acme", [])
    window.step_day(1)
    assert window.readout.text() == "No data stored for A.AS."
    window.close()


def test_sparkline_cell_has_accessible_text(qapp):
    """The trend cell is empty on screen but reads the name, direction and change."""
    entry = WatchlistEntry(
        symbol="A.AS", name="Acme", last_close=12.0, change_pct=1.0, as_of=date(2026, 1, 3),
        trend=(10.0, 11.0, 12.0))
    model = WatchlistModel([entry])
    column = next(c for c in range(model.columnCount())
                  if model.headerData(c, Qt.Horizontal) == "Trend")
    index = model.index(0, column)
    text = model.data(index, Qt.AccessibleTextRole)
    assert text == "Acme, trend. Last 3 closes: ▲ +20.00%"
    assert model.data(index, Qt.AccessibleDescriptionRole) == text
    assert model.data(model.index(0, 0), Qt.AccessibleTextRole) is None


def test_sparkline_without_enough_data_says_so(qapp):
    """A row with too little data reads that there is not enough for a trend."""
    entry = WatchlistEntry(
        symbol="A.AS", name="Acme", last_close=None, change_pct=None, as_of=None, trend=())
    model = WatchlistModel([entry])
    column = next(c for c in range(model.columnCount())
                  if model.headerData(c, Qt.Horizontal) == "Trend")
    assert "Not enough data for a trend" in model.data(
        model.index(0, column), Qt.AccessibleTextRole)
