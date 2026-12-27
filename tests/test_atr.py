"""Tests for the ATR volatility indicator and its chart panel (task 45)."""

import os
from datetime import date, timedelta

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import (  # noqa: E402
    AtrSetting,
    Bars,
    IndicatorSettings,
    atr_line,
    describe_atr,
    latest_atr,
)
from aexapp.indicators import atr  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def make_rows(n=60, spread=2.0):
    """Build ``n`` daily rows whose high and low are ``spread`` apart.

    :param n: Number of days.
    :param spread: High minus low of every day.
    :returns: The rows, oldest first.
    """
    start = date(2026, 1, 1)
    return [
        PriceRow("A.AS", start + timedelta(days=i), 10, 10 + spread / 2, 10 - spread / 2, 10, 10,
                 1000)
        for i in range(n)
    ]


def test_atr_of_a_constant_range_is_that_range():
    """With high minus low of 2 every day and no gaps, the ATR is 2 from day ``period``."""
    out = atr([11] * 6, [9] * 6, [10] * 6, period=3)
    assert out[:2] == [None, None]
    assert out[2:] == pytest.approx([2.0] * 4)


def test_the_true_range_counts_a_gap_from_the_previous_close():
    """A day that opens far above the previous close has a larger true range than high - low."""
    # Day 2 trades between 20 and 21 after a close of 10: the true range is 11, not 1.
    out = atr([11, 21], [9, 20], [10, 20.5], period=1)
    assert out == pytest.approx([2.0, 11.0])


def test_wilder_smoothing_after_the_first_average():
    """The first ATR is the mean of the true ranges; later ones are smoothed."""
    highs, lows, closes = [11, 12, 13], [9, 10, 11], [10, 11, 12]
    out = atr(highs, lows, closes, period=2)
    assert out[1] == pytest.approx(2.0)
    # True range of day 3: max(2, |13-11|, |11-11|) = 2, so (2 * 1 + 2) / 2 = 2.
    assert out[2] == pytest.approx(2.0)
    out = atr([11, 12, 20], [9, 10, 11], [10, 11, 15], period=2)
    assert out[2] == pytest.approx((2.0 + 9.0) / 2)  # true range of day 3 is 20 - 11 = 9


def test_short_or_empty_input_gives_none_not_an_error():
    """Too little data is all ``None``; an empty input is an empty list."""
    assert atr([], [], []) == []
    assert atr([2], [1], [1.5], period=14) == [None]


def test_a_missing_value_blanks_only_what_depends_on_it():
    """A ``nan`` close restarts the average; the days before it keep their value."""
    n = 8
    closes = [10.0] * n
    closes[4] = float("nan")
    out = atr([11.0] * n, [9.0] * n, closes, period=2)
    assert out[1] == pytest.approx(2.0) and out[3] == pytest.approx(2.0)
    assert out[4] is None and out[5] is None
    assert out[6] == pytest.approx(2.0)


def test_bad_arguments_raise():
    """A period below 1 and lists of different length are programming errors."""
    with pytest.raises(ValueError):
        atr([1], [1], [1], period=0)
    with pytest.raises(ValueError):
        atr([1, 2], [1], [1], period=2)


def test_the_setting_clamps_its_period():
    """A bad period can never reach the maths."""
    assert AtrSetting(True, 500).period == 100
    assert AtrSetting(True, 0).period == 2
    assert AtrSetting().label == "ATR 14" and not AtrSetting().on


def test_line_hover_text_and_latest_value():
    """The ATR line has one value per bar; the hover text and the latest value agree."""
    bars = Bars.from_rows(make_rows(30))
    values = atr_line(bars, 14)
    assert len(values) == 30 and np.isnan(values[12]) and values[13] == pytest.approx(2.0)
    assert describe_atr(values, "ATR 14", 12) == "  ATR 14 -"
    assert describe_atr(values, "ATR 14", 29) == "  ATR 14 2.00"
    assert describe_atr(None, "ATR 14", 0) == ""
    assert latest_atr(values) == pytest.approx(2.0)
    assert latest_atr(atr_line(bars, 100)) is None and latest_atr(None) is None
    assert len(atr_line(Bars.from_rows([]), 14)) == 0


def test_the_panel_follows_the_checkbox_and_shares_the_time_axis(qapp):
    """Ticking the box shows the panel with a legend naming the latest value."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.show()
    assert not window.atr_plot.isVisible()
    window.atr_check.setChecked(True)
    assert window.atr_plot.isVisible()
    assert window.atr_plot.vb.state["linkedViews"][0]() is window.price_plot.vb
    assert [label.text for _, label in window.atr_legend.items] == ["ATR 14: 2.00"]
    window.show_bar(59)
    assert window.readout.text().endswith("ATR 14 2.00")
    window.atr_check.setChecked(False)
    assert not window.atr_plot.isVisible()
    assert "ATR" not in window.readout.text()


def test_the_period_is_configurable_and_remembered(qapp):
    """Changing the period redraws; the choice is part of the saved indicator settings."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.atr_check.setChecked(True)
    window.atr_period.setValue(5)
    assert window.atr == AtrSetting(True, 5)
    assert window.atr_check.text() == "ATR 5"
    saved = window.indicator_settings.to_dict()["panels"]["atr"]
    assert saved == {"on": True, "period": 5}
    assert IndicatorSettings.from_dict(window.indicator_settings.to_dict()).atr == AtrSetting(
        True, 5)
    assert "ATR" in window.advanced_button.text()


def test_a_chart_without_data_keeps_the_controls_disabled(qapp):
    """No prices: the ATR controls are off and nothing fails."""
    window = ChartWindow("A.AS", "Alpha", [])
    assert not window.atr_check.isEnabled() and window.atr_plot is None
    window.set_atr(AtrSetting(True, 14))


def test_damaged_saved_values_fall_back():
    """A hand-edited file with nonsense for the ATR gives the default."""
    data = IndicatorSettings().to_dict()
    data["panels"]["atr"] = {"on": "yes", "period": "x"}
    assert IndicatorSettings.from_dict(data).atr == AtrSetting()
    data["panels"]["atr"] = {"on": True, "period": 9999}
    assert IndicatorSettings.from_dict(data).atr == AtrSetting(True, 100)
