"""Tests for the ADX trend strength indicator and its chart panel (task 46)."""

import math
import os
from datetime import date, timedelta

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import (  # noqa: E402
    ADX_STRONG,
    AdxSetting,
    Bars,
    IndicatorSettings,
    adx_lines,
    describe_adx,
    latest_values,
)
from aexapp.indicators import adx  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow, IndicatorStore  # noqa: E402

#: Wide enough to allow for the taller date axis on macOS (see the RSI panel tests).
MAX_GAP = 50

#: Six days checked by hand with a period of 2 (see the first test).
HIGHS = [10, 11, 12, 11.5, 12.5, 13]
LOWS = [9, 10, 10.5, 10, 11, 12]
CLOSES = [9.5, 10.5, 11.5, 10.5, 12, 12.8]


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def reference(highs, lows, closes, period):
    """Compute the ADX the long way, from whole lists, to check :func:`adx` against.

    :param highs: Highest prices.
    :param lows: Lowest prices.
    :param closes: Closing prices.
    :param period: ADX period.
    :returns: ``(adx, plus_di, minus_di)`` as lists with ``None`` while there is no value.
    """
    n = len(closes)
    tr, pdm, mdm = [], [], []
    for i in range(1, n):
        up, down = highs[i] - highs[i - 1], lows[i - 1] - lows[i]
        pdm.append(up if up > down and up > 0 else 0.0)
        mdm.append(down if down > up and down > 0 else 0.0)
        tr.append(max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]),
                      abs(lows[i] - closes[i - 1])))
    s_tr, s_p, s_m = sum(tr[:period]), sum(pdm[:period]), sum(mdm[:period])
    plus, minus, dx = {}, {}, {}
    for k in range(period - 1, n - 1):
        if k >= period:
            s_tr += tr[k] - s_tr / period
            s_p += pdm[k] - s_p / period
            s_m += mdm[k] - s_m / period
        plus[k + 1], minus[k + 1] = 100 * s_p / s_tr, 100 * s_m / s_tr
        dx[k + 1] = 100 * abs(plus[k + 1] - minus[k + 1]) / (plus[k + 1] + minus[k + 1])
    out = [None] * n
    first = 2 * period - 1
    if n > first:
        out[first] = sum(dx[j] for j in range(period, first + 1)) / period
        for j in range(first + 1, n):
            out[j] = (out[j - 1] * (period - 1) + dx[j]) / period
    return (out, [plus.get(i) for i in range(n)], [minus.get(i) for i in range(n)])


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
    """Period 2: +DI 66.7 and -DI 0 on day 2, then 33.3 and 16.7; the first ADX is 66.7."""
    out = adx(HIGHS, LOWS, CLOSES, period=2)
    assert out.plus_di[:2] == [None, None] and out.adx[:3] == [None, None, None]
    assert out.plus_di[2] == pytest.approx(200 / 3)
    assert out.minus_di[2] == pytest.approx(0.0)
    assert out.plus_di[3] == pytest.approx(100 / 3)
    assert out.minus_di[3] == pytest.approx(50 / 3)
    assert out.adx[3] == pytest.approx((100 + 100 / 3) / 2)


def test_it_agrees_with_a_second_implementation():
    """On a wandering price the three series equal the long-hand computation."""
    highs, lows, closes = wobble()
    for period in (3, 14):
        want = reference(highs, lows, closes, period)
        got = adx(highs, lows, closes, period)
        for ours, theirs in zip((got.adx, got.plus_di, got.minus_di), want, strict=True):
            assert [v is None for v in ours] == [v is None for v in theirs]
            assert [v for v in ours if v is not None] == pytest.approx(
                [v for v in theirs if v is not None])


def test_the_series_start_where_the_method_says():
    """The DI lines start on day ``period``, the ADX on day ``2 * period - 1``."""
    highs, lows, closes = wobble(40)
    out = adx(highs, lows, closes, 14)
    assert out.plus_di.index(next(v for v in out.plus_di if v is not None)) == 14
    assert out.adx.index(next(v for v in out.adx if v is not None)) == 27
    assert len(out.adx) == len(out.plus_di) == len(out.minus_di) == 40


def test_a_steady_rise_is_a_strong_upward_trend():
    """Every day higher: +DI above -DI, and an ADX far above 25."""
    n = 60
    highs = [11 + i for i in range(n)]
    lows = [9 + i for i in range(n)]
    closes = [10 + i for i in range(n)]
    out = adx(highs, lows, closes, 14)
    assert out.plus_di[-1] > out.minus_di[-1]
    assert out.minus_di[-1] == pytest.approx(0.0)
    assert out.adx[-1] > 80


def test_a_sideways_price_has_a_low_adx():
    """A price that zigzags without going anywhere has a weak trend."""
    n = 80
    closes = [100 + (1 if i % 2 else -1) for i in range(n)]
    highs = [c + 1 for c in closes]
    lows = [c - 1 for c in closes]
    assert adx(highs, lows, closes, 14).adx[-1] < ADX_STRONG


def test_a_flat_price_gives_zero_not_an_error():
    """No movement at all: the true range is zero, so everything is 0 and nothing divides by 0."""
    out = adx([10] * 20, [10] * 20, [10] * 20, 3)
    assert out.plus_di[-1] == 0.0 and out.minus_di[-1] == 0.0 and out.adx[-1] == 0.0


def test_missing_values_restart_the_calculation_and_bad_input_raises():
    """A missing close blanks the days around it, short input is fine, junk raises."""
    highs, lows, closes = wobble(60)
    closes[30] = None
    out = adx(highs, lows, closes, 5)
    assert out.adx[30] is None and out.plus_di[30] is None
    assert out.adx[31] is None and out.plus_di[35] is None and out.plus_di[36] is not None
    assert out.adx[-1] is not None
    assert adx([], [], []).adx == []
    assert adx([1.0], [1.0], [1.0]).adx == [None]
    with pytest.raises(ValueError):
        adx([1], [1], [1], period=0)
    with pytest.raises(ValueError):
        adx([1, 2], [1], [1])


def test_the_setting_is_clamped_and_describes_itself():
    """The period stays within 2..100 whatever is stored."""
    assert AdxSetting(True, 0).period == 2
    assert AdxSetting(True, 1000).period == 100
    assert AdxSetting().label == "ADX 14" and AdxSetting().on is False


def test_the_lines_and_hover_text_come_from_stored_bars():
    """``adx_lines`` works on the bars alone; the hover text says strong or weak."""
    highs, lows, closes = wobble()
    bars = Bars.from_rows(make_rows(highs, lows, closes))
    lines = adx_lines(bars, 5)
    assert set(lines) == {"adx", "plus", "minus"} and len(lines["adx"]) == 80
    assert adx_lines(Bars.from_rows([]), 5) == {}
    assert describe_adx({}, "ADX 5", 0) == ""
    assert describe_adx(lines, "ADX 5", 0) == "  ADX 5 -"
    strong = {k: np.array([30.0, 20.0]) if k == "adx" else np.array([31.0, 1.0])
              for k in lines}
    assert describe_adx(strong, "ADX 14", 0) == "  ADX 14 30.0 strong (+DI 31.0, -DI 31.0)"
    assert describe_adx(strong, "ADX 14", 1) == "  ADX 14 20.0 weak (+DI 1.0, -DI 1.0)"
    assert describe_adx({"adx": np.array([25.0]), "plus": np.array([1.0]),
                         "minus": np.array([2.0])}, "ADX 14", 0).split()[3] == "weak"
    newest = latest_values(lines)
    assert newest["adx"] == pytest.approx(lines["adx"][-1])
    assert latest_values({"adx": np.array([np.nan])}) == {"adx": None}


def test_the_choice_is_stored_with_the_panels_and_read_tolerantly():
    """The ADX is stored under ``panels``; junk gives the defaults."""
    data = IndicatorSettings(adx=AdxSetting(True, 20)).to_dict()
    assert data["panels"]["adx"] == {"on": True, "period": 20}
    assert IndicatorSettings.from_dict(data).adx == AdxSetting(True, 20)
    assert IndicatorSettings.from_dict({"panels": {"adx": {"on": "x", "period": "y"}}}
                                       ).adx == AdxSetting()
    assert IndicatorSettings.from_dict({"panels": {"adx": {"on": True, "period": 9999}}}
                                       ).adx.period == 100


def chart(**kwargs):
    """Open a chart on a wandering price.

    :param kwargs: Extra arguments for the window.
    :returns: The window.
    """
    return ChartWindow("A.AS", "Alpha", make_rows(*wobble()), **kwargs)


def test_the_panel_draws_three_lines_and_the_25_line(qapp):
    """Ticking shows the panel with ADX, +DI and -DI, a legend with values, and a line at 25."""
    window = chart()
    window.resize(1000, 700)
    window.show()
    assert not window.adx_plot.isVisible()
    window.adx_check.setChecked(True)
    assert window.adx_plot.isVisible() and len(window._adx_items) == 3
    names = [text.text for _, text in window.adx_legend.items]
    assert names[0].startswith("ADX 14: ") and names[1].startswith("+DI: ")
    assert names[2].startswith("-DI: ")
    levels = [item.value() for item in window.adx_plot.items
              if type(item).__name__ == "InfiniteLine"]
    assert 25.0 in levels
    assert window.adx_plot.getAxis("bottom").isVisible()
    assert not window.volume_plot.getAxis("bottom").isVisible()
    window.adx_check.setChecked(False)
    assert not window.adx_plot.isVisible() and window._adx_items == []
    QApplication.processEvents()
    window.close()


def test_the_panel_shares_the_time_axis(qapp):
    """Zooming the price chart moves the ADX panel with it."""
    window = chart()
    window.show()
    window.adx_check.setChecked(True)
    window.price_plot.setXRange(window.bars.x[10], window.bars.x[40], padding=0)
    qapp.processEvents()
    qapp.processEvents()    # the new panel gets its size, then takes over the days
    assert window.adx_plot.viewRange()[0] == pytest.approx(window.price_plot.viewRange()[0])
    window.close()


def test_the_hover_line_shows_the_adx(qapp):
    """The read-out gets the ADX, its strength word and both DI values."""
    window = chart()
    window.show()
    window.set_adx(AdxSetting(True, 5))
    window.show_bar(40)
    text = window.readout.text()
    assert "ADX 5" in text and ("strong" in text or "weak" in text) and "+DI" in text
    window.show_bar(2)
    assert "ADX 5 -" in window.readout.text()
    window.close()


def test_changing_the_period_redraws_and_updates_the_label(qapp):
    """A new period changes the axis label and the first day that has an ADX."""
    window = chart()
    window.adx_check.setChecked(True)
    window.adx_period.setValue(5)
    assert window.adx.period == 5 and window.adx.label == "ADX 5"
    assert int(np.argmax(~np.isnan(window._adx_lines["adx"]))) == 9
    assert window.adx_period.accessibleName() == "ADX period in days"
    window.close()


def test_hidden_panel_reserves_no_space(qapp):
    """While the ADX is off the plots fill the window; ticking and unticking restores that."""
    window = chart()
    window.resize(1000, 620)
    window.show()
    for _ in range(3):
        qapp.processEvents()
    full = window.glw.height()
    assert full - window.volume_plot.sceneBoundingRect().bottom() < MAX_GAP
    window.adx_check.setChecked(True)
    window.adx_check.setChecked(False)
    for _ in range(3):
        qapp.processEvents()
    assert full - window.volume_plot.sceneBoundingRect().bottom() < MAX_GAP
    window.close()


def test_a_chart_without_prices_has_disabled_controls(qapp):
    """No stored prices: the controls are disabled and setting the choice does not fail."""
    window = ChartWindow("A.AS", "Alpha", [])
    assert not window.adx_check.isEnabled() and not window.adx_period.isEnabled()
    window.set_adx(AdxSetting(True, 14))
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
    first.set_adx(AdxSetting(True, 20))
    assert store.saved.adx == AdxSetting(True, 20)
    first.close()
    second = chart(indicator_store=choice)
    assert second.adx == AdxSetting(True, 20) and second.adx_plot.maximumHeight() > 0
    assert "ADX" in second.active_advanced()
    second.close()


def test_the_controls_are_in_the_tab_order_and_explained(qapp):
    """Both controls are reachable with Tab and have the plain-language tips."""
    from aexapp.explanations import CONTROL_TIPS, explanation

    window = chart()
    chain = window.control_chain()
    assert window.adx_check in chain and window.adx_period in chain
    assert window.adx_check.toolTip() == explanation("adx").tip
    assert window.adx_period.toolTip() == CONTROL_TIPS["adx_period"]
    window.close()
