"""Tests for the MACD panel under the candlestick chart (offscreen Qt)."""

import os
from datetime import date, timedelta

import numpy as np
import pyqtgraph as pg
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp import indicators  # noqa: E402
from aexapp.chartdata import (  # noqa: E402
    Bars,
    MacdSetting,
    Overlays,
    RsiSetting,
    describe_macd,
    macd_lines,
)
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.axis_link import AxisLinker  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402
from aexapp.ui.indicator_dialog import MacdDialog  # noqa: E402

#: The most blank space allowed under the bottom plot: its date axis, which is taller with the
#: macOS font (33 pixels there, under 30 on Linux). A panel that was hidden but still reserved
#: its share would leave a gap of over 100 pixels.
MAX_GAP = 50


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def make_rows(n=300):
    """Build ``n`` daily rows with a wobbling, drifting close."""
    start = date(2025, 1, 1)
    rows = []
    for i in range(n):
        close = 100.0 + (3 if i % 2 else -2) + 10 * np.sin(i / 15)
        rows.append(PriceRow("A.AS", start + timedelta(days=i), close, close + 1, close - 1,
                             close, close, 100))
    return rows


def legend_names(window):
    """Return the names in the MACD legend."""
    return [label.text for _, label in window.macd_legend.items]


def test_setting_defaults_clamping_and_order():
    """Defaults are 12/26/9; silly or swapped periods are put right."""
    s = MacdSetting()
    assert (s.fast, s.slow, s.signal) == (12, 26, 9) and s.label == "MACD 12/26/9"
    s = MacdSetting(fast=40, slow=10, signal=0)
    assert (s.fast, s.slow, s.signal) == (10, 40, 2)
    s = MacdSetting(fast=20, slow=20)
    assert s.fast < s.slow
    s = MacdSetting(fast=10**6, slow=10**6)
    assert (s.fast, s.slow) == (199, 200)


def test_lines_come_from_the_indicators_module():
    """The chart's three series are the indicators module's, aligned with the bars."""
    bars = Bars.from_rows(make_rows())
    lines = macd_lines(bars, MacdSetting(True))
    expected = indicators.macd(bars.close.tolist(), 12, 26, 9)
    assert np.isnan(lines["macd"][24]) and not np.isnan(lines["macd"][25])
    assert np.isnan(lines["signal"][32]) and not np.isnan(lines["signal"][33])
    assert lines["macd"][200] == pytest.approx(expected.macd[200])
    assert lines["histogram"][200] == pytest.approx(lines["macd"][200] - lines["signal"][200])
    assert all(len(v) == len(bars) for v in lines.values())
    assert macd_lines(Bars.from_rows([]), MacdSetting(True)) == {}


def test_describe_macd():
    """The hover text names the three values, with dashes in warm-up."""
    lines = {"macd": np.array([np.nan, 1.2]), "signal": np.array([np.nan, 0.95]),
             "histogram": np.array([np.nan, 0.25])}
    assert describe_macd(lines, 0) == "  MACD - Signal - Hist -"
    assert describe_macd(lines, 1) == "  MACD 1.20 Signal 0.95 Hist 0.25"
    assert describe_macd({}, 0) == ""


def test_off_at_start(qapp):
    """The panel is hidden and takes no hover text until ticked."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    assert window.macd == MacdSetting() and not window.macd_check.isChecked()
    assert not window.macd_plot.isVisible() and "MACD" not in window.readout.text().split("  ")[-1]
    assert window.macd_check.text() == "MACD 12/26/9"


def test_ticking_shows_lines_histogram_and_zero_line(qapp):
    """Histogram bars plus a MACD and a signal line, named in the panel's legend."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.macd_check.setChecked(True)
    assert window.macd_plot.isVisible()
    kinds = [type(i) for i in window._macd_items]
    assert kinds.count(pg.BarGraphItem) == 1 and kinds.count(pg.PlotDataItem) == 2
    assert legend_names(window) == ["MACD 12/26", "Signal 9"]
    assert "MACD " in window.readout.text() and "Hist " in window.readout.text()
    bar = window._macd_items[0]
    assert len(bar.opts["brushes"]) == len(window.bars)
    window.macd_check.setChecked(False)
    assert window._macd_items == [] and legend_names(window) == []
    assert not window.macd_plot.isVisible()


def test_axis_follows_visible_values_and_includes_zero(qapp):
    """The MACD value axis spans the visible values and zero."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.macd_check.setChecked(True)
    window.show_range(window.bars.x[100], window.bars.x[160])
    mask = (window.bars.x >= window.bars.x[100]) & (window.bars.x <= window.bars.x[160])
    values = np.concatenate([window._macd_lines[k][mask] for k in window._macd_lines])
    low, high = window.macd_plot.viewRange()[1]
    assert low <= min(0, np.nanmin(values)) and high >= max(0, np.nanmax(values))


def test_shares_the_time_axis(qapp):
    """Zooming the price chart zooms the MACD panel, also via another linked window."""
    a = ChartWindow("A.AS", "Alpha", make_rows())
    b = ChartWindow("A.AS", "Alpha", make_rows())
    linker = AxisLinker()
    linker.add(a.time_plot)
    linker.add(b.time_plot)
    b.macd_check.setChecked(True)
    a.show_range(a.bars.x[20], a.bars.x[90])
    assert b.macd_plot.viewRange()[0] == pytest.approx(a.price_plot.viewRange()[0])


def test_dates_sit_under_the_bottom_most_panel(qapp):
    """Volume, RSI or MACD carries the time labels, whichever is lowest and visible."""
    window = ChartWindow("A.AS", "Alpha", make_rows())

    def axes():
        return [p.getAxis("bottom").isVisible()
                for p in (window.volume_plot, window.rsi_plot, window.macd_plot)]

    assert axes() == [True, False, False]
    window.set_rsi(RsiSetting(True))
    assert axes() == [False, True, False]
    window.macd_check.setChecked(True)
    assert axes() == [False, False, True]
    window.set_rsi(RsiSetting(False))
    assert axes() == [False, False, True]
    window.macd_check.setChecked(False)
    assert axes() == [True, False, False]


def test_parameters_change_everything(qapp):
    """New periods recompute, rename the checkbox and the legend."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.set_macd(MacdSetting(True, 5, 35, 5))
    assert window.macd_check.text() == "MACD 5/35/5"
    assert legend_names(window) == ["MACD 5/35", "Signal 5"]
    assert np.isnan(window._macd_lines["macd"][33]) and not np.isnan(
        window._macd_lines["macd"][34])


def test_short_history_does_not_fail(qapp):
    """Fewer bars than the slow period: nothing to draw but no error."""
    window = ChartWindow("A.AS", "Alpha", make_rows(10))
    window.macd_check.setChecked(True)
    assert "MACD - Signal - Hist -" in window.readout.text()


def test_dialog_and_button(qapp, monkeypatch):
    """The dialog reports its choice and orders swapped periods; OK applies, Cancel doesn't."""
    dialog = MacdDialog(MacdSetting(False))
    dialog.on_box.setChecked(True)
    dialog.fast.setValue(30)
    dialog.slow.setValue(10)
    assert dialog.setting() == MacdSetting(True, 10, 30, 9)
    window = ChartWindow("A.AS", "Alpha", make_rows())
    monkeypatch.setattr(MacdDialog, "exec", lambda self: MacdDialog.Rejected)
    window.edit_macd()
    assert window.macd == MacdSetting()

    def accept(self):
        self.on_box.setChecked(True)
        self.signal.setValue(5)
        return MacdDialog.Accepted

    monkeypatch.setattr(MacdDialog, "exec", accept)
    window.edit_macd()
    assert window.macd == MacdSetting(True, 12, 26, 5)
    assert window.macd_check.isChecked() and window.macd_check.text() == "MACD 12/26/5"


def test_no_data_disables_controls(qapp):
    """No stored prices: controls are off and setting the panel does not fail."""
    window = ChartWindow("A.AS", "Alpha", [])
    assert window.macd_plot is None
    assert not window.macd_check.isEnabled() and not window.macd_button.isEnabled()
    window.set_macd(MacdSetting(True))


def test_hidden_panels_reserve_no_space(qapp):
    """With RSI and MACD off the plots fill the window; with both on they share it."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.resize(1000, 700)
    window.show()
    window.set_rsi(RsiSetting(True))
    window.macd_check.setChecked(True)
    window.macd_check.setChecked(False)
    window.set_rsi(RsiSetting(False))
    for _ in range(3):
        qapp.processEvents()
    assert window.glw.height() - window.volume_plot.sceneBoundingRect().bottom() < MAX_GAP


def test_window_stays_narrow_with_every_indicator_on(qapp):
    """All controls and a long hover line must fit a small screen (1000 pixels wide)."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    # Windows draws wider text than Linux; 1.5 times the font leaves a safe margin.
    font = window.font()
    font.setPointSizeF(font.pointSizeF() * 1.5)
    window.setFont(font)
    window.resize(1000, 700)
    window.show()
    window.set_advanced_open(True)  # the widest case: every control in view
    window.set_overlays(Overlays(sma=True, ema=True))
    window.band_check.setChecked(True)
    window.set_rsi(RsiSetting(True))
    window.macd_check.setChecked(True)
    for _ in range(3):
        qapp.processEvents()
    assert window.minimumSizeHint().width() <= 1000
    assert window.width() <= 1000
