"""Tests for the RSI panel under the candlestick chart (offscreen Qt)."""

import os
from datetime import date, timedelta

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp import indicators  # noqa: E402
from aexapp.chartdata import (  # noqa: E402
    RSI_MAX_PERIOD,
    Bars,
    RsiSetting,
    describe_rsi,
    rsi_line,
)
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.axis_link import AxisLinker  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402

#: The most blank space allowed under the bottom plot: its date axis, which is taller with the
#: macOS font (33 pixels there, under 30 on Linux). A panel that was hidden but still reserved
#: its share would leave a gap of over 100 pixels.
MAX_GAP = 50


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def make_rows(n=300, rising=True):
    """Build ``n`` daily rows; closes rise by one a day, or wobble when ``rising`` is false."""
    start = date(2025, 1, 1)
    rows = []
    for i in range(n):
        close = float(i + 1) if rising else 100.0 + (3 if i % 2 else -2) + i * 0.01
        rows.append(PriceRow("A.AS", start + timedelta(days=i), close, close + 1, close - 1,
                             close, close, 100))
    return rows


def test_setting_keeps_period_in_range():
    """A silly period can never reach the maths."""
    assert RsiSetting(period=0).period == 2
    assert RsiSetting(period=10**6).period == RSI_MAX_PERIOD
    assert RsiSetting().period == 14 and RsiSetting().label == "RSI 14"


def test_rsi_line_matches_the_indicators_module():
    """The chart's values are the indicators module's, aligned with the bars."""
    bars = Bars.from_rows(make_rows(80, rising=False))
    expected = indicators.rsi(bars.close.tolist(), 14)
    line = rsi_line(bars, 14)
    assert len(line) == len(bars)
    assert np.isnan(line[0]) and not np.isnan(line[-1])
    assert line[-1] == pytest.approx(expected[-1])
    assert np.nanmin(line) >= 0 and np.nanmax(line) <= 100


def test_rsi_line_without_bars_is_empty():
    """No data gives no values and no error."""
    assert len(rsi_line(Bars.from_rows([]), 14)) == 0


def test_describe_rsi():
    """The hover text names the RSI, with a dash before its first value."""
    values = np.array([np.nan, 63.24])
    assert describe_rsi(values, "RSI 14", 0) == "  RSI 14 -"
    assert describe_rsi(values, "RSI 14", 1) == "  RSI 14 63.2"
    assert describe_rsi(None, "RSI 14", 0) == ""


def test_panel_is_hidden_until_ticked(qapp):
    """RSI is off at the start: no panel, no hover text."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    assert window.rsi == RsiSetting()
    assert not window.rsi_check.isChecked()
    assert not window.rsi_plot.isVisible()
    assert "RSI" not in window.readout.text()
    assert window.rsi_check.text() == "RSI 14" and window.rsi_period.value() == 14


def test_ticking_shows_panel_with_reference_lines(qapp):
    """The panel appears with a purple line and guides at 30 and 70, fixed to 0..100."""
    window = ChartWindow("A.AS", "Alpha", make_rows(300, rising=False))
    window.rsi_check.setChecked(True)
    assert window.rsi.on and window.rsi_plot.isVisible()
    guides = sorted(i.value() for i in window.rsi_plot.items
                    if i.__class__.__name__ == "InfiniteLine")
    assert guides == [30.0, 70.0]
    assert window.rsi_plot.viewRange()[1] == [0, 100]
    xs, ys = window._rsi_item.getData()
    assert len(ys) == len(window.bars)
    assert "RSI 14 " in window.readout.text()
    window.rsi_check.setChecked(False)
    assert not window.rsi_plot.isVisible() and "RSI" not in window.readout.text()


def test_period_box_changes_the_line(qapp):
    """A new period recomputes the RSI and renames the checkbox and axis."""
    window = ChartWindow("A.AS", "Alpha", make_rows(300, rising=False))
    window.rsi_check.setChecked(True)
    before = window._rsi_values.copy()
    window.rsi_period.setValue(5)
    assert window.rsi == RsiSetting(True, 5)
    assert window.rsi_check.text() == "RSI 5"
    assert not np.array_equal(before, window._rsi_values, equal_nan=True)
    assert np.isnan(window._rsi_values[4]) and not np.isnan(window._rsi_values[5])


def test_panel_shares_the_time_axis(qapp):
    """Zooming the price chart zooms the RSI panel, and the time labels move down."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.rsi_check.setChecked(True)
    window.show_range(window.bars.x[10], window.bars.x[60])
    assert window.rsi_plot.viewRange()[0] == pytest.approx(window.price_plot.viewRange()[0])
    assert window.rsi_plot.getAxis("bottom").isVisible()
    assert not window.volume_plot.getAxis("bottom").isVisible()
    window.rsi_check.setChecked(False)
    assert window.volume_plot.getAxis("bottom").isVisible()


def test_time_plot_still_links_with_other_charts(qapp):
    """The linker uses the price plot, so the RSI follows it across windows."""
    a = ChartWindow("A.AS", "Alpha", make_rows())
    b = ChartWindow("A.AS", "Alpha", make_rows())
    linker = AxisLinker()
    linker.add(a.time_plot)
    linker.add(b.time_plot)
    b.rsi_check.setChecked(True)
    a.show_range(a.bars.x[20], a.bars.x[90])
    assert b.rsi_plot.viewRange()[0] == pytest.approx(a.price_plot.viewRange()[0])


def test_no_data_disables_rsi_controls(qapp):
    """A chart without data has no panel and the controls are off."""
    window = ChartWindow("A.AS", "Alpha", [])
    assert window.rsi_plot is None
    assert not window.rsi_check.isEnabled() and not window.rsi_period.isEnabled()
    window.set_rsi(RsiSetting(True, 14))  # must not raise


def test_hidden_panel_reserves_no_space(qapp):
    """While RSI is off the plots fill the window; ticking and unticking restores that."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.resize(1000, 620)
    window.show()
    for _ in range(3):
        qapp.processEvents()
    full = window.glw.height()
    assert full - window.volume_plot.sceneBoundingRect().bottom() < MAX_GAP
    window.rsi_check.setChecked(True)
    window.rsi_check.setChecked(False)
    for _ in range(3):
        qapp.processEvents()
    assert full - window.volume_plot.sceneBoundingRect().bottom() < MAX_GAP
