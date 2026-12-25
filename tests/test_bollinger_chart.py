"""Tests for the Bollinger Bands drawn over the price chart (offscreen Qt)."""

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
    BollingerSetting,
    Overlays,
    bollinger_lines,
    describe_bollinger,
)
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import BAND_COLOUR, ChartWindow  # noqa: E402
from aexapp.ui.indicator_dialog import BollingerDialog  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def make_rows(n=300):
    """Build ``n`` daily rows with a wobbling close."""
    start = date(2025, 1, 1)
    rows = []
    for i in range(n):
        close = 100.0 + (3 if i % 2 else -2) + i * 0.1
        rows.append(PriceRow("A.AS", start + timedelta(days=i), close, close + 1, close - 1,
                             close, close, 100))
    return rows


def labels(window):
    """Return the legend texts of a chart."""
    return [label.text for _, label in window.legend.items]


def test_setting_is_clamped_and_labelled():
    """Silly parameters never reach the maths; the label shows both numbers."""
    s = BollingerSetting(period=0, deviations=99)
    assert s.period == 2 and s.deviations == 5.0
    assert BollingerSetting(deviations=0.0).deviations == 0.5
    assert BollingerSetting(deviations=float("nan")).deviations == 2.0
    assert BollingerSetting(period=10**9).period == 1000
    assert BollingerSetting().label == "Bollinger 20, 2"
    assert BollingerSetting(deviations=1.5).label == "Bollinger 20, 1.5"


def test_lines_come_from_the_indicators_module():
    """Middle is the SMA, and the outer bands are the indicators module's values."""
    bars = Bars.from_rows(make_rows())
    lines = bollinger_lines(bars, BollingerSetting(True, 20, 2.0))
    expected = indicators.bollinger(bars.close.tolist(), 20, 2.0)
    assert np.isnan(lines["middle"][18]) and not np.isnan(lines["middle"][19])
    assert lines["upper"][250] == pytest.approx(expected.upper[250])
    assert lines["lower"][250] == pytest.approx(expected.lower[250])
    assert lines["middle"][250] == pytest.approx(indicators.sma(bars.close.tolist(), 20)[250])
    assert (lines["upper"][19:] >= lines["middle"][19:]).all()
    assert bollinger_lines(Bars.from_rows([]), BollingerSetting(True)) == {}


def test_describe_bollinger():
    """The hover text lists upper, middle and lower, or dashes in warm-up."""
    lines = {"upper": np.array([np.nan, 110.0]), "middle": np.array([np.nan, 100.0]),
             "lower": np.array([np.nan, 90.0])}
    assert describe_bollinger(lines, 0) == "  BB - / - / -"
    assert describe_bollinger(lines, 1) == "  BB 110.00 / 100.00 / 90.00"
    assert describe_bollinger({}, 0) == ""


def test_off_at_start(qapp):
    """The bands are off until the user ticks the box."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    assert window.bollinger == BollingerSetting() and not window.band_check.isChecked()
    assert window._band_items == [] and "BB" not in window.readout.text()
    assert window.band_check.text() == "Bollinger 20, 2"


def test_ticking_draws_three_lines_and_a_shaded_area(qapp):
    """Three lines in one colour, a fill between upper and lower, one legend entry."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.band_check.setChecked(True)
    plots = [i for i in window._band_items if isinstance(i, pg.PlotDataItem)]
    fills = [i for i in window._band_items if isinstance(i, pg.FillBetweenItem)]
    assert len(plots) == 3 and len(fills) == 1
    assert all(p.opts["pen"].color().name().lower() == BAND_COLOUR.lower() for p in plots)
    assert fills[0].curves[0] is plots[0] and fills[0].curves[1] is plots[2]
    assert labels(window) == ["Bollinger 20, 2"] and window.legend.isVisible()
    assert "BB " in window.readout.text()
    window.band_check.setChecked(False)
    assert window._band_items == [] and labels(window) == []
    assert not window.legend.isVisible()


def test_bands_and_averages_share_the_legend(qapp):
    """Turning one on or off leaves the other's legend entry alone."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.set_overlays(Overlays(sma=True))
    window.band_check.setChecked(True)
    assert sorted(labels(window)) == ["Bollinger 20, 2", "SMA 20"]
    window.set_overlays(Overlays(sma=False))
    assert labels(window) == ["Bollinger 20, 2"]
    window.band_check.setChecked(False)
    assert labels(window) == []


def test_parameters_change_the_bands(qapp):
    """A wider multiplier moves the outer bands out; the checkbox text follows."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.set_bollinger(BollingerSetting(True, 20, 1.0))
    narrow = window._band_lines["upper"][250] - window._band_lines["middle"][250]
    window.set_bollinger(BollingerSetting(True, 20, 3.0))
    wide = window._band_lines["upper"][250] - window._band_lines["middle"][250]
    assert wide == pytest.approx(3 * narrow)
    assert window.band_check.text() == "Bollinger 20, 3"
    assert labels(window) == ["Bollinger 20, 3"]


def test_survives_range_changes_and_fits_the_axis(qapp):
    """Zooming keeps the bands, and the value axis includes them."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.set_bollinger(BollingerSetting(True, 20, 5.0))
    window.select_range("1M")
    window.select_range("Max")
    assert len(window._band_items) == 4
    window.show_range(window.bars.x[100], window.bars.x[130])
    mask = (window.bars.x >= window.bars.x[100]) & (window.bars.x <= window.bars.x[130])
    assert window.price_plot.viewRange()[1][0] <= window._band_lines["lower"][mask].min()
    assert window.price_plot.viewRange()[1][1] >= window._band_lines["upper"][mask].max()


def test_short_history_draws_nothing_but_does_not_fail(qapp):
    """Fewer bars than the period: no values, so no lines, and no error."""
    window = ChartWindow("A.AS", "Alpha", make_rows(10))
    window.band_check.setChecked(True)
    assert window._band_items == []
    assert "BB - / - / -" in window.readout.text()


def test_dialog_and_button(qapp, monkeypatch):
    """The dialog reports its choice; OK applies it, Cancel changes nothing."""
    dialog = BollingerDialog(BollingerSetting(False, 20, 2.0))
    dialog.on_box.setChecked(True)
    dialog.period.setCurrentText("")
    dialog.deviations.setValue(2.5)
    assert dialog.setting() == BollingerSetting(True, 20, 2.5)
    window = ChartWindow("A.AS", "Alpha", make_rows())
    monkeypatch.setattr(BollingerDialog, "exec", lambda self: BollingerDialog.Rejected)
    window.edit_bollinger()
    assert window.bollinger == BollingerSetting()

    def accept(self):
        self.on_box.setChecked(True)
        self.period.setCurrentText("50")
        self.deviations.setValue(1.5)
        return BollingerDialog.Accepted

    monkeypatch.setattr(BollingerDialog, "exec", accept)
    window.edit_bollinger()
    assert window.bollinger == BollingerSetting(True, 50, 1.5)
    assert window.band_check.isChecked() and window.band_check.text() == "Bollinger 50, 1.5"


def test_no_data_disables_controls(qapp):
    """No stored prices: the controls are off and setting the bands does not fail."""
    window = ChartWindow("A.AS", "Alpha", [])
    assert not window.band_check.isEnabled() and not window.band_button.isEnabled()
    window.set_bollinger(BollingerSetting(True))
