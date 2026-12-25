"""Tests for the moving average overlays on the price chart (offscreen Qt)."""

import os
from datetime import date, timedelta

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import (  # noqa: E402
    MAX_PERIOD,
    Bars,
    Overlays,
    describe_overlays,
    overlay_lines,
)
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import EMA_COLOUR, SMA_COLOUR, ChartWindow  # noqa: E402
from aexapp.ui.indicator_dialog import OverlayDialog  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def make_rows(n=300):
    """Build ``n`` daily rows whose close is the day number (1, 2, 3, ...)."""
    start = date(2025, 1, 1)
    return [
        PriceRow("A.AS", start + timedelta(days=i), i + 1, i + 2, i, i + 1, i + 1, 100)
        for i in range(n)
    ]


def test_periods_are_kept_in_range():
    """A silly period can never reach the maths."""
    assert Overlays(sma_period=0, ema_period=-5).sma_period == 2
    assert Overlays(sma_period=0, ema_period=-5).ema_period == 2
    assert Overlays(sma_period=10**9).sma_period == MAX_PERIOD
    assert Overlays(sma_period=20).sma_label == "SMA 20"
    assert Overlays(ema_period=50).ema_label == "EMA 50"


def test_overlay_lines_come_from_the_indicators_over_the_whole_history():
    """The SMA of closes 1..300 at day i is the mean of the last 20 days."""
    bars = Bars.from_rows(make_rows())
    lines = overlay_lines(bars, Overlays(sma=True, sma_period=20, ema=True, ema_period=50))
    assert list(lines) == ["SMA 20", "EMA 50"]
    assert np.isnan(lines["SMA 20"][18]) and lines["SMA 20"][19] == pytest.approx(10.5)
    assert lines["SMA 20"][299] == pytest.approx(290.5)
    assert np.isnan(lines["EMA 50"][48]) and lines["EMA 50"][49] == pytest.approx(25.5)
    assert all(len(v) == len(bars) for v in lines.values())


def test_overlay_lines_empty_when_off_or_no_data():
    """Nothing enabled, or no bars, gives no lines."""
    assert overlay_lines(Bars.from_rows(make_rows()), Overlays()) == {}
    assert overlay_lines(Bars.from_rows([]), Overlays(sma=True)) == {}


def test_describe_overlays_shows_values_and_dashes():
    """The hover text names each average, with a dash before its first value."""
    lines = {"SMA 20": np.array([np.nan, 105.3]), "EMA 50": np.array([np.nan, np.nan])}
    assert describe_overlays(lines, 0) == "  SMA 20 -  EMA 50 -"
    assert describe_overlays(lines, 1) == "  SMA 20 105.30  EMA 50 -"
    assert describe_overlays({}, 0) == ""


def test_chart_starts_without_overlays(qapp):
    """Averages are off until the user asks for them."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    assert window.overlays == Overlays()
    assert not window.sma_check.isChecked() and not window.ema_check.isChecked()
    assert window._overlay_items == [] and not window.legend.isVisible()
    assert window.sma_check.text() == "SMA 20" and window.ema_check.text() == "EMA 50"


def test_checkbox_draws_a_labelled_line_and_unchecking_removes_it(qapp):
    """Ticking SMA adds a solid blue line named in the legend; unticking removes it."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.show()
    window.sma_check.setChecked(True)
    assert window.overlays.sma and len(window._overlay_items) == 1
    item = window._overlay_items[0]
    assert item.name() == "SMA 20"
    assert item.opts["pen"].color().name().lower() == SMA_COLOUR.lower()
    assert [label.text for _, label in window.legend.items] == ["SMA 20"]
    assert window.legend.isVisible()
    window.sma_check.setChecked(False)
    assert window._overlay_items == [] and window.legend.items == []
    assert not window.legend.isVisible()


def test_ema_is_dashed_and_in_another_colour(qapp):
    """The two averages differ by colour, dash style and label."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.set_overlays(Overlays(sma=True, ema=True))
    sma_item, ema_item = window._overlay_items
    assert ema_item.opts["pen"].color().name().lower() == EMA_COLOUR.lower()
    assert ema_item.opts["pen"].style() != sma_item.opts["pen"].style()
    assert [label.text for _, label in window.legend.items] == ["SMA 20", "EMA 50"]


def test_changing_the_period_relabels_everything(qapp):
    """A new period changes the line, the legend and the checkbox text."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.set_overlays(Overlays(sma=True, sma_period=10))
    assert window.sma_check.text() == "SMA 10"
    assert [label.text for _, label in window.legend.items] == ["SMA 10"]
    assert window._overlay_lines["SMA 10"][9] == pytest.approx(5.5)


def test_overlay_survives_range_changes(qapp):
    """Zooming or pressing a range button keeps the lines, correct at the left edge."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.set_overlays(Overlays(sma=True, sma_period=20))
    window.select_range("1M")
    window.select_range("Max")
    assert len(window._overlay_items) == 1
    window.show_range(window.bars.x[100], window.bars.x[130])
    # Left edge of a zoomed view still has a value: it was computed over the whole history.
    assert window._overlay_lines["SMA 20"][100] == pytest.approx(91.5)


def test_value_axis_includes_the_average(qapp):
    """The price axis stretches to show an average that lies outside the candles."""
    rows = make_rows(120)
    window = ChartWindow("A.AS", "Alpha", rows)
    window.show_range(window.bars.x[100], window.bars.x[119])
    window.set_overlays(Overlays(sma=True, sma_period=100))  # far below the recent candles
    low = window._overlay_lines["SMA 100"][100:120].min()
    assert window.price_plot.viewRange()[1][0] <= low


def test_hover_text_shows_the_averages(qapp):
    """The read-out line adds each average's value for the bar under the mouse."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.set_overlays(Overlays(sma=True, sma_period=20))
    window.show_bar(299)
    assert window.readout.text().endswith("SMA 20 290.50")
    window.show_bar(3)
    assert window.readout.text().endswith("SMA 20 -")


def test_dialog_returns_the_choice_and_keeps_the_old_period_when_empty(qapp):
    """The dialog reports ticks and periods; an empty field falls back to the old value."""
    dialog = OverlayDialog(Overlays(sma=False, sma_period=20, ema=True, ema_period=50))
    assert dialog.ema_box.isChecked() and not dialog.sma_box.isChecked()
    dialog.sma_box.setChecked(True)
    dialog.sma_period.setCurrentText("200")
    dialog.ema_period.setCurrentText("")
    assert dialog.overlays() == Overlays(True, 200, True, 50)
    assert [dialog.sma_period.itemText(i) for i in range(dialog.sma_period.count())][:4] == [
        "10", "20", "50", "100"]


def test_edit_button_applies_the_dialog(qapp, monkeypatch):
    """OK in the dialog applies it to the chart; Cancel changes nothing."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    monkeypatch.setattr(OverlayDialog, "exec", lambda self: OverlayDialog.Rejected)
    window.edit_overlays()
    assert window.overlays == Overlays()

    def accept(self):
        self.sma_box.setChecked(True)
        self.sma_period.setCurrentText("50")
        return OverlayDialog.Accepted

    monkeypatch.setattr(OverlayDialog, "exec", accept)
    window.edit_overlays()
    assert window.overlays == Overlays(True, 50, False, 50)
    assert window.sma_check.isChecked() and window.sma_check.text() == "SMA 50"


def test_chart_without_data_disables_the_controls(qapp):
    """No stored prices: nothing to average, so the controls are off."""
    window = ChartWindow("A.AS", "Alpha", [])
    assert not window.sma_check.isEnabled() and not window.overlay_button.isEnabled()
    window.set_overlays(Overlays(sma=True))  # must not fail
