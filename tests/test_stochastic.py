"""Tests for the Stochastic Oscillator and its chart panel (task 47)."""

import math
import os
from datetime import date, timedelta

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import (  # noqa: E402
    STOCH_OVERBOUGHT,
    STOCH_OVERSOLD,
    Bars,
    IndicatorSettings,
    StochasticSetting,
    describe_stochastic,
    latest_values,
    stochastic_lines,
)
from aexapp.indicators import stochastic  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow, IndicatorStore  # noqa: E402
from aexapp.ui.indicator_dialog import StochasticDialog  # noqa: E402

#: Wide enough to allow for the taller date axis on macOS (see the RSI panel tests).
MAX_GAP = 50

#: Six days checked by hand (see the first test).
HIGHS = [10, 11, 12, 11.5, 12.5, 13]
LOWS = [9, 10, 10.5, 10, 11, 12]
CLOSES = [9.5, 10.5, 11.5, 10.5, 12, 12.8]


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def reference(highs, lows, closes, k_period, d_period, smooth):
    """Compute ``%K`` and ``%D`` the long way, to check :func:`stochastic` against.

    :param highs: Highest prices.
    :param lows: Lowest prices.
    :param closes: Closing prices.
    :param k_period: Days of the range.
    :param d_period: Days of ``%D``.
    :param smooth: Days of smoothing.
    :returns: ``(k, d)`` as lists with ``None`` while there is no value.
    """
    n = len(closes)
    raw = [None] * n
    for i in range(k_period - 1, n):
        top = max(highs[i - k_period + 1:i + 1])
        bottom = min(lows[i - k_period + 1:i + 1])
        raw[i] = 50.0 if top == bottom else 100 * (closes[i] - bottom) / (top - bottom)

    def average(values, period):
        return [None if i < period - 1 or None in values[i - period + 1:i + 1]
                else sum(values[i - period + 1:i + 1]) / period for i in range(n)]

    k = average(raw, smooth)
    return k, average(k, d_period)


def wobble(n=80):
    """Build ``n`` days of a wandering price with highs, lows and closes.

    :param n: Number of days.
    :returns: ``(highs, lows, closes)``.
    """
    closes = [100 + 8 * math.sin(i / 7) + i * 0.15 + (i % 3) * 0.4 for i in range(n)]
    highs = [c + 1.0 + (i % 4) * 0.3 for i, c in enumerate(closes)]
    lows = [c - 1.0 - (i % 5) * 0.2 for i, c in enumerate(closes)]
    return highs, lows, closes


def make_rows(highs, lows, closes):
    """Build daily rows from highs, lows and closes.

    :param highs: Highest prices.
    :param lows: Lowest prices.
    :param closes: Closing prices.
    :returns: The rows, oldest first.
    """
    start = date(2026, 1, 1)
    return [PriceRow("A.AS", start + timedelta(days=i), c, h, low, c, c, 1000)
            for i, (h, low, c) in enumerate(zip(highs, lows, closes, strict=True))]


def test_a_small_case_checked_by_hand():
    """Range 3, no smoothing: raw 83.3, 25, 80, 93.3; %D over 2 days is 54.2, 52.5, 86.7."""
    out = stochastic(HIGHS, LOWS, CLOSES, k_period=3, d_period=2, smooth=1)
    assert out.k[:2] == [None, None]
    assert out.k[2:] == pytest.approx([250 / 3, 25, 80, 280 / 3])
    assert out.d[:3] == [None, None, None]
    assert out.d[3:] == pytest.approx([(250 / 3 + 25) / 2, 52.5, (80 + 280 / 3) / 2])
    slow = stochastic(HIGHS, LOWS, CLOSES, k_period=3, d_period=2, smooth=2)
    assert slow.k[3:] == pytest.approx([(250 / 3 + 25) / 2, 52.5, (80 + 280 / 3) / 2])
    assert slow.d[4] == pytest.approx((slow.k[3] + slow.k[4]) / 2)


def test_it_agrees_with_a_second_implementation():
    """On a wandering price %K and %D equal the long-hand computation."""
    highs, lows, closes = wobble()
    for periods in ((14, 3, 3), (5, 2, 1), (9, 4, 2)):
        want = reference(highs, lows, closes, *periods)
        got = stochastic(highs, lows, closes, *periods)
        for ours, theirs in zip((got.k, got.d), want, strict=True):
            assert [v is None for v in ours] == [v is None for v in theirs]
            assert [v for v in ours if v is not None] == pytest.approx(
                [v for v in theirs if v is not None])


def test_the_series_start_where_the_method_says():
    """With 14, 3, 3 the first %K is on day 15 and the first %D on day 17."""
    highs, lows, closes = wobble(40)
    out = stochastic(highs, lows, closes)
    assert out.k.index(next(v for v in out.k if v is not None)) == 15
    assert out.d.index(next(v for v in out.d if v is not None)) == 17
    assert len(out.k) == len(out.d) == 40


def test_values_stay_between_0_and_100_and_follow_the_range():
    """A close at the top of its range is 100, at the bottom 0, and nothing leaves 0..100."""
    highs, lows, closes = wobble()
    out = stochastic(highs, lows, closes, 14, 3, 1)
    assert all(0 <= v <= 100 for v in out.k if v is not None)
    rising = stochastic([i + 1 for i in range(30)], [i for i in range(30)],
                        [i + 1 for i in range(30)], 5, 3, 1)
    assert rising.k[-1] == pytest.approx(100.0)
    falling = stochastic([30 - i for i in range(30)], [29 - i for i in range(30)],
                         [29 - i for i in range(30)], 5, 3, 1)
    assert falling.k[-1] == pytest.approx(0.0)


def test_a_flat_range_gives_the_middle_not_an_error():
    """No movement at all: the range is zero, so the value is 50 and nothing divides by 0."""
    out = stochastic([10] * 10, [10] * 10, [10] * 10, 3, 2, 1)
    assert out.k[-1] == 50.0 and out.d[-1] == 50.0


def test_missing_values_leave_gaps_and_bad_input_raises():
    """A missing close blanks the day, a missing high the windows holding it; junk raises."""
    highs, lows, closes = wobble(40)
    closes[20] = None
    out = stochastic(highs, lows, closes, 5, 3, 1)
    assert out.k[20] is None and out.k[21] is not None
    assert out.d[20] is None and out.d[22] is None and out.d[23] is not None
    highs[30] = None
    out = stochastic(highs, lows, closes, 5, 3, 1)
    assert all(out.k[i] is None for i in range(30, 35)) and out.k[35] is not None
    assert stochastic([], [], []).k == []
    assert stochastic([1.0], [1.0], [1.0]).k == [None]
    with pytest.raises(ValueError):
        stochastic([1], [1], [1], k_period=0)
    with pytest.raises(ValueError):
        stochastic([1], [1], [1], smooth=0)
    with pytest.raises(ValueError):
        stochastic([1, 2], [1], [1])


def test_the_setting_is_clamped_and_describes_itself():
    """Every period stays within 1..100 whatever is stored."""
    setting = StochasticSetting(True, 0, 1000, -3)
    assert (setting.k, setting.d, setting.smooth) == (1, 100, 1)
    assert StochasticSetting().label == "Stochastic 14/3/3" and StochasticSetting().on is False


def test_the_lines_and_hover_text_come_from_stored_bars():
    """``stochastic_lines`` works on the bars alone; the hover text names the zone."""
    highs, lows, closes = wobble()
    bars = Bars.from_rows(make_rows(highs, lows, closes))
    lines = stochastic_lines(bars, StochasticSetting(True, 5, 3, 3))
    assert set(lines) == {"k", "d"} and len(lines["k"]) == 80
    assert stochastic_lines(Bars.from_rows([]), StochasticSetting()) == {}
    assert describe_stochastic({}, "Stochastic 5/3/3", 0) == ""
    assert describe_stochastic(lines, "Stochastic 5/3/3", 0) == "  Stochastic 5/3/3 %K - %D -"
    zones = {"k": np.array([85.0, 15.0, 50.0]), "d": np.array([70.0, 30.0, np.nan])}
    assert describe_stochastic(zones, "S", 0) == "  S %K 85.0 overbought %D 70.0"
    assert describe_stochastic(zones, "S", 1) == "  S %K 15.0 oversold %D 30.0"
    assert describe_stochastic(zones, "S", 2) == "  S %K 50.0 %D -"
    edge = {"k": np.array([STOCH_OVERBOUGHT, STOCH_OVERSOLD]), "d": np.array([1.0, 1.0])}
    assert "overbought" not in describe_stochastic(edge, "S", 0)
    assert "oversold" not in describe_stochastic(edge, "S", 1)
    assert latest_values(lines)["k"] == pytest.approx(lines["k"][-1])


def test_the_choice_is_stored_with_the_panels_and_read_tolerantly():
    """The oscillator is stored under ``panels``; junk gives the defaults."""
    data = IndicatorSettings(stochastic=StochasticSetting(True, 9, 4, 2)).to_dict()
    assert data["panels"]["stochastic"] == {"on": True, "k": 9, "d": 4, "smooth": 2}
    assert IndicatorSettings.from_dict(data).stochastic == StochasticSetting(True, 9, 4, 2)
    junk = IndicatorSettings.from_dict({"panels": {"stochastic": {"on": "x", "k": "y"}}})
    assert junk.stochastic == StochasticSetting()
    big = IndicatorSettings.from_dict({"panels": {"stochastic": {"on": True, "k": 9999}}})
    assert big.stochastic.k == 100


def chart(**kwargs):
    """Open a chart on a wandering price.

    :param kwargs: Extra arguments for the window.
    :returns: The window.
    """
    return ChartWindow("A.AS", "Alpha", make_rows(*wobble()), **kwargs)


def test_the_panel_draws_two_lines_and_the_20_and_80_lines(qapp):
    """Ticking shows the panel with %K and %D, a legend with values, and the two levels."""
    window = chart()
    window.resize(1000, 700)
    window.show()
    assert not window.stoch_plot.isVisible()
    window.stoch_check.setChecked(True)
    assert window.stoch_plot.isVisible() and len(window._stoch_items) == 2
    names = [text.text for _, text in window.stoch_legend.items]
    assert names[0].startswith("%K: ") and names[1].startswith("%D: ")
    levels = {item.value() for item in window.stoch_plot.items
              if type(item).__name__ == "InfiniteLine"}
    assert {20.0, 80.0} <= levels
    assert window.stoch_plot.getAxis("bottom").isVisible()
    assert not window.volume_plot.getAxis("bottom").isVisible()
    window.stoch_check.setChecked(False)
    assert not window.stoch_plot.isVisible() and window._stoch_items == []
    QApplication.processEvents()
    window.close()


def test_the_panel_shares_the_time_axis(qapp):
    """Zooming the price chart moves the panel with it."""
    window = chart()
    window.show()
    window.stoch_check.setChecked(True)
    window.price_plot.setXRange(window.bars.x[10], window.bars.x[40], padding=0)
    qapp.processEvents()
    qapp.processEvents()    # the new panel gets its size, then takes over the days
    assert window.stoch_plot.viewRange()[0] == pytest.approx(window.price_plot.viewRange()[0])
    window.close()


def test_the_panel_sits_below_the_adx_panel(qapp):
    """With both on, the date axis is only on the bottom one, the oscillator."""
    window = chart()
    window.resize(1000, 800)
    window.show()
    window.adx_check.setChecked(True)
    window.stoch_check.setChecked(True)
    assert window.stoch_plot.getAxis("bottom").isVisible()
    assert not window.adx_plot.getAxis("bottom").isVisible()
    assert (window.stoch_plot.sceneBoundingRect().top()
            >= window.adx_plot.sceneBoundingRect().bottom() - 1)
    window.close()


def test_the_hover_line_shows_the_oscillator(qapp):
    """The read-out gets %K and %D, and dashes while there is not enough history."""
    window = chart()
    window.show()
    window.set_stochastic(StochasticSetting(True, 5, 3, 3))
    window.show_bar(40)
    text = window.readout.text()
    assert "Stochastic 5/3/3 %K " in text and "%D " in text
    window.show_bar(2)
    assert "Stochastic 5/3/3 %K - %D -" in window.readout.text()
    window.close()


def test_changing_the_periods_redraws_and_updates_the_label(qapp):
    """New periods change the label and the first day that has a value."""
    window = chart()
    window.stoch_check.setChecked(True)
    window.set_stochastic(StochasticSetting(True, 5, 3, 2))
    assert window.stochastic.label == "Stochastic 5/3/2"
    assert window.stoch_check.text() == "Stochastic 5/3/2"
    assert int(np.argmax(~np.isnan(window._stoch_lines["k"]))) == 5
    window.close()


def test_hidden_panel_reserves_no_space(qapp):
    """While the oscillator is off the plots fill the window; on and off restores that."""
    window = chart()
    window.resize(1000, 620)
    window.show()
    for _ in range(3):
        qapp.processEvents()
    full = window.glw.height()
    assert full - window.volume_plot.sceneBoundingRect().bottom() < MAX_GAP
    window.stoch_check.setChecked(True)
    window.stoch_check.setChecked(False)
    for _ in range(3):
        qapp.processEvents()
    assert full - window.volume_plot.sceneBoundingRect().bottom() < MAX_GAP
    window.close()


def test_a_chart_without_prices_has_disabled_controls(qapp):
    """No stored prices: the controls are disabled and setting the choice does not fail."""
    window = ChartWindow("A.AS", "Alpha", [])
    assert not window.stoch_check.isEnabled() and not window.stoch_button.isEnabled()
    window.set_stochastic(StochasticSetting(True))
    window.close()


def test_dialog_and_button(qapp, monkeypatch):
    """The dialog reports its choice; OK applies it and Cancel does not."""
    dialog = StochasticDialog(StochasticSetting())
    dialog.on_box.setChecked(True)
    dialog.k.setValue(9)
    dialog.d.setValue(4)
    dialog.smooth.setValue(1)
    assert dialog.setting() == StochasticSetting(True, 9, 4, 1)
    window = chart()
    monkeypatch.setattr(StochasticDialog, "exec", lambda self: StochasticDialog.Rejected)
    window.edit_stochastic()
    assert window.stochastic == StochasticSetting()

    def accept(self):
        self.on_box.setChecked(True)
        self.d.setValue(5)
        return StochasticDialog.Accepted

    monkeypatch.setattr(StochasticDialog, "exec", accept)
    window.edit_stochastic()
    assert window.stochastic == StochasticSetting(True, 14, 5, 3)
    assert window.stoch_check.isChecked() and window.stoch_check.text() == "Stochastic 14/5/3"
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
    first.set_stochastic(StochasticSetting(True, 9, 3, 3))
    assert store.saved.stochastic == StochasticSetting(True, 9, 3, 3)
    first.close()
    second = chart(indicator_store=choice)
    assert second.stochastic == StochasticSetting(True, 9, 3, 3)
    assert second.stoch_plot.maximumHeight() > 0
    assert "Stochastic" in second.active_advanced()
    second.close()


def test_the_controls_are_in_the_tab_order_and_explained(qapp):
    """Both controls are reachable with Tab and the checkbox has the plain-language tip."""
    from aexapp.explanations import explanation

    window = chart()
    chain = window.control_chain()
    assert window.stoch_check in chain and window.stoch_button in chain
    assert window.stoch_check.toolTip() == explanation("stochastic").tip
    window.close()
