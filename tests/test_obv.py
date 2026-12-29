"""Tests for On-Balance Volume and its chart panel (task 48)."""

import math
import os
from datetime import date, timedelta

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import (  # noqa: E402
    Bars,
    IndicatorSettings,
    describe_obv,
    format_volume,
    obv_line,
)
from aexapp.indicators import obv  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow, IndicatorStore  # noqa: E402

#: Wide enough to allow for the taller date axis on macOS (see the RSI panel tests).
MAX_GAP = 50


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def make_rows(closes, volumes):
    """Build daily rows from closes and volumes.

    :param closes: Closing prices.
    :param volumes: Traded volumes.
    :returns: The rows, oldest first.
    """
    start = date(2026, 1, 1)
    return [PriceRow("A.AS", start + timedelta(days=i), c, c + 1, c - 1, c, c, v)
            for i, (c, v) in enumerate(zip(closes, volumes, strict=True))]


def wobble(n=80):
    """Build ``n`` days of a wandering price with a changing volume.

    :param n: Number of days.
    :returns: ``(closes, volumes)``.
    """
    closes = [100 + 8 * math.sin(i / 7) + i * 0.15 + (i % 3) * 0.4 for i in range(n)]
    volumes = [1000 + 37 * (i % 11) for i in range(n)]
    return closes, volumes


def test_a_small_case_checked_by_hand():
    """Up adds, down subtracts, unchanged keeps the total: 0, +200, +50, +50, -250."""
    closes = [10, 11, 10.5, 10.5, 9]
    volumes = [100, 200, 150, 120, 300]
    assert obv(closes, volumes) == [0, 200, 50, 50, -250]


def test_it_agrees_with_a_second_implementation():
    """On a wandering price OBV equals the long-hand running total."""
    closes, volumes = wobble()
    want = [0.0]
    for i in range(1, len(closes)):
        step = volumes[i] * ((closes[i] > closes[i - 1]) - (closes[i] < closes[i - 1]))
        want.append(want[-1] + step)
    assert obv(closes, volumes) == pytest.approx(want)


def test_a_missing_close_leaves_a_gap_and_the_next_day_uses_the_last_close():
    """No close, no value; the day after compares with the last known close."""
    out = obv([10, None, 12, float("nan"), 11], [5, 6, 7, 8, 9])
    assert out == [0, None, 7, None, -2]


def test_a_missing_volume_counts_as_none_and_the_first_day_is_zero():
    """A missing volume adds nothing; the series starts at 0 whatever the first volume is."""
    assert obv([1, 2, 3], [50, None, 20]) == [0, 0, 20]
    assert obv([5], [999]) == [0]
    assert obv([], []) == []


def test_bad_input_is_rejected():
    """Lists of different lengths raise ValueError."""
    with pytest.raises(ValueError):
        obv([1, 2], [1])


def test_the_chart_line_uses_the_stored_bars_and_is_empty_without_volume():
    """The line is as long as the bars, nan for an index and empty for no bars."""
    closes, volumes = wobble(30)
    bars = Bars.from_rows(make_rows(closes, volumes))
    line = obv_line(bars)
    assert len(line) == 30 and line[0] == 0
    assert line[-1] == pytest.approx(obv(closes, volumes)[-1])
    index = Bars.from_rows(make_rows(closes, [0] * 30))
    assert np.isnan(obv_line(index)).all() and len(obv_line(index)) == 30
    assert len(obv_line(Bars.from_rows([]))) == 0


def test_volumes_are_written_short():
    """Large numbers get a k, M or B; small ones keep their digits."""
    assert format_volume(900) == "900"
    assert format_volume(-350_000) == "-350k"
    assert format_volume(1_250_000) == "1.25M"
    assert format_volume(-2_500_000_000) == "-2.50B"


def test_hover_text():
    """The hover line shows the value, a dash without one, and nothing while off."""
    values = np.array([0.0, 1_250_000.0, np.nan])
    assert describe_obv(values, 1) == "  OBV 1.25M"
    assert describe_obv(values, 2) == "  OBV -"
    assert describe_obv(None, 0) == ""
    assert describe_obv(np.array([]), 0) == ""


def test_settings_round_trip_and_bad_values():
    """The choice is stored under panels and a damaged value means off."""
    data = IndicatorSettings(obv=True).to_dict()
    assert data["panels"]["obv"] == {"on": True}
    assert IndicatorSettings.from_dict(data).obv is True
    assert IndicatorSettings.from_dict({"panels": {"obv": {"on": "yes"}}}).obv is False
    assert IndicatorSettings.from_dict({"panels": {"obv": 5}}).obv is False


def chart(volumes=None, **kwargs):
    """Open a chart on a wandering price.

    :param volumes: Volumes to use instead of the made-up ones.
    :param kwargs: Extra arguments for the window.
    :returns: The window.
    """
    closes, made_up = wobble()
    return ChartWindow("A.AS", "Alpha", make_rows(closes, volumes or made_up), **kwargs)


def test_the_panel_draws_the_line_and_the_zero_line(qapp):
    """Ticking shows the panel with one line, the zero line and the date axis."""
    window = chart()
    window.resize(1000, 700)
    window.show()
    assert not window.obv_plot.isVisible()
    window.obv_check.setChecked(True)
    assert window.obv_plot.isVisible() and len(window._obv_items) == 1
    assert [t.text for _, t in window.obv_legend.items] == ["OBV"]
    assert any(type(item).__name__ == "InfiniteLine" and item.value() == 0
               for item in window.obv_plot.items)
    assert window.obv_plot.getAxis("bottom").isVisible()
    assert not window.volume_plot.getAxis("bottom").isVisible()
    window.obv_check.setChecked(False)
    assert not window.obv_plot.isVisible() and window._obv_items == []
    QApplication.processEvents()
    window.close()


def test_the_line_accumulates_volume_on_up_days_and_subtracts_on_down_days(qapp):
    """The drawn values equal the running total of the stored data."""
    window = chart()
    window.set_obv(True)
    drawn = window._obv_items[0].getData()[1]
    assert list(drawn) == pytest.approx(obv(list(window.bars.close), list(window.bars.volume)))
    day = 20
    step = window._obv_values[day] - window._obv_values[day - 1]
    sign = np.sign(window.bars.close[day] - window.bars.close[day - 1])
    assert step == pytest.approx(sign * window.bars.volume[day])
    window.close()


def test_the_panel_shares_the_time_axis(qapp):
    """Zooming the price chart moves the panel with it."""
    window = chart()
    window.show()
    window.obv_check.setChecked(True)
    window.price_plot.setXRange(window.bars.x[10], window.bars.x[40], padding=0)
    qapp.processEvents()
    qapp.processEvents()    # the new panel gets its size, then takes over the days
    assert window.obv_plot.viewRange()[0] == pytest.approx(window.price_plot.viewRange()[0])
    window.close()


def test_the_panel_sits_below_the_stochastic_panel(qapp):
    """With both on, the date axis is only on the bottom one, the OBV."""
    window = chart()
    window.resize(1000, 800)
    window.show()
    window.stoch_check.setChecked(True)
    window.obv_check.setChecked(True)
    assert window.obv_plot.getAxis("bottom").isVisible()
    assert not window.stoch_plot.getAxis("bottom").isVisible()
    assert (window.obv_plot.sceneBoundingRect().top()
            >= window.stoch_plot.sceneBoundingRect().bottom() - 1)
    window.close()


def test_the_vertical_scale_follows_the_visible_days(qapp):
    """Zooming in fits the panel to the OBV values of the days on show."""
    window = chart()
    window.show()
    window.obv_check.setChecked(True)
    window.price_plot.setXRange(window.bars.x[10], window.bars.x[30], padding=0)
    window._fit_y()
    shown = window._obv_values[10:31]
    low, high = window.obv_plot.viewRange()[1]
    assert low <= shown.min() and high >= shown.max()
    assert high - low < (np.nanmax(window._obv_values) - np.nanmin(window._obv_values)) * 3
    window.close()


def test_the_hover_line_shows_the_value(qapp):
    """The read-out gets the OBV of the selected day."""
    window = chart()
    window.show()
    assert "OBV" not in window.readout.text()
    window.set_obv(True)
    window.show_bar(40)
    assert f"OBV {format_volume(float(window._obv_values[40]))}" in window.readout.text()
    window.show_bar(0)
    assert "OBV 0" in window.readout.text()
    window.close()


def test_an_index_without_volume_gets_an_empty_panel(qapp):
    """No volume: nothing is drawn, the axis says so and nothing fails."""
    window = chart(volumes=[0] * 80)
    window.set_obv(True)
    window.show_bar(10)
    assert window._obv_items == []
    assert window.obv_plot.getAxis("left").labelText == "OBV (no volume)"
    assert "OBV -" in window.readout.text()
    window.close()


def test_hidden_panel_reserves_no_space(qapp):
    """While OBV is off the plots fill the window; on and off restores that."""
    window = chart()
    window.resize(1000, 620)
    window.show()
    for _ in range(3):
        qapp.processEvents()
    full = window.glw.height()
    assert full - window.volume_plot.sceneBoundingRect().bottom() < MAX_GAP
    window.obv_check.setChecked(True)
    window.obv_check.setChecked(False)
    for _ in range(3):
        qapp.processEvents()
    assert full - window.volume_plot.sceneBoundingRect().bottom() < MAX_GAP
    window.close()


def test_a_chart_without_prices_has_a_disabled_control(qapp):
    """No stored prices: the box is disabled and setting the choice does not fail."""
    window = ChartWindow("A.AS", "Alpha", [])
    assert not window.obv_check.isEnabled()
    window.set_obv(True)
    window.close()


class Store:
    """An in-memory indicator store."""

    def __init__(self):
        """Start with the defaults."""
        self.saved = IndicatorSettings()

    def load(self):
        """Return the saved choice."""
        return self.saved

    def save(self, chosen):
        """Remember a choice.

        :param chosen: The choice.
        """
        self.saved = chosen


def test_the_choice_is_remembered_and_named_when_folded(qapp):
    """A second chart opens with the panel on, and the folded button names it."""
    store = Store()
    choice = IndicatorStore(load=store.load, save=store.save)
    first = chart(indicator_store=choice)
    first.set_obv(True)
    assert store.saved.obv is True
    first.close()
    second = chart(indicator_store=choice)
    assert second.obv and second.obv_check.isChecked()
    assert second.obv_plot.maximumHeight() > 0
    assert "OBV" in second.active_advanced()
    second.close()


def test_the_control_is_in_the_tab_order_and_explained(qapp):
    """The box is reachable with Tab and has the plain-language tip."""
    from aexapp.explanations import explanation

    window = chart()
    assert window.obv_check in window.control_chain()
    assert window.obv_check.toolTip() == explanation("obv").tip
    window.close()
