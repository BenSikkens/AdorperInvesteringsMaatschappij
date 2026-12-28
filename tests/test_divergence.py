"""Tests for the price/RSI divergence marks (task 56)."""

import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import (  # noqa: E402
    Bars,
    DivergenceSetting,
    IndicatorSettings,
    bar_divergences,
)
from aexapp.divergence import (  # noqa: E402
    BEARISH,
    BULLISH,
    DEFAULT_LOOKBACK,
    describe_divergence,
    find_divergences,
)
from aexapp.indicators import rsi  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow, IndicatorStore  # noqa: E402

#: A hard fall to 90, a bounce, then a slow drift down to 89: a lower low with a higher RSI.
BULL = ([100.0] * 10 + [100 - i * 2.5 for i in range(1, 5)] + [90 + i * 2.5 for i in range(1, 5)]
        + [100 - i * 1.0 for i in range(1, 12)] + [89 + i * 2.0 for i in range(1, 6)])
#: The same shape upside down: a higher high with a lower RSI.
BEAR = [200 - c for c in BULL]
PERIOD = 5


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def days(n):
    """Return ``n`` consecutive dates.

    :param n: How many.
    :returns: The dates.
    """
    return [date(2026, 1, 1) + timedelta(days=i) for i in range(n)]


def make_rows(closes):
    """Build daily rows around the given closes.

    :param closes: Closing prices.
    :returns: The rows, oldest first.
    """
    return [PriceRow("A.AS", d, c, c + 0.5, c - 0.5, c, c, 1000)
            for d, c in zip(days(len(closes)), closes, strict=True)]


def test_a_lower_low_with_a_higher_rsi_low_is_bullish():
    """The price makes a lower low (89 against 90) while the RSI makes a higher low."""
    found = find_divergences(days(len(BULL)), BULL, rsi(BULL, PERIOD))
    assert [(d.kind, d.first, d.second) for d in found] == [(BULLISH, 13, 28)]
    one = found[0]
    assert (one.price_first, one.price_second) == (90.0, 89.0)
    assert one.rsi_second > one.rsi_first
    assert one.name == "Bullish divergence"


def test_a_higher_high_with_a_lower_rsi_high_is_bearish():
    """The mirror image gives a bearish divergence on the same days."""
    found = find_divergences(days(len(BEAR)), BEAR, rsi(BEAR, PERIOD))
    assert [(d.kind, d.first, d.second) for d in found] == [(BEARISH, 13, 28)]
    assert found[0].price_second > found[0].price_first
    assert found[0].rsi_second < found[0].rsi_first
    assert found[0].name == "Bearish divergence"


def test_the_lookback_limits_how_far_apart_the_swings_may_be():
    """The swings are 15 bars apart: a look-back of 14 finds nothing, 15 finds it."""
    values = rsi(BULL, PERIOD)
    assert find_divergences(days(len(BULL)), BULL, values, lookback=14) == []
    assert len(find_divergences(days(len(BULL)), BULL, values, lookback=15)) == 1
    assert DEFAULT_LOOKBACK == 20


def test_the_lookback_is_clamped_and_junk_gives_the_default():
    """A look-back outside 5..100 is brought into range; nan or text gives 20."""
    assert DivergenceSetting(True, 1).lookback == 5
    assert DivergenceSetting(True, 1000).lookback == 100
    assert DivergenceSetting(True, float("nan")).lookback == 20
    assert DivergenceSetting(True, "x").lookback == 20
    assert DivergenceSetting().on is False and DivergenceSetting().lookback == 20


def test_no_divergence_when_price_and_rsi_agree():
    """A lower low with a lower RSI low is no divergence."""
    values = rsi(BULL, PERIOD)
    lowered = list(values)
    lowered[28] = 0.0  # the later RSI low is now below the earlier one
    assert find_divergences(days(len(BULL)), BULL, lowered) == []


def test_missing_values_and_short_input_never_raise():
    """Too little data, a missing RSI or a missing close gives nothing, not an error."""
    assert find_divergences([], [], []) == []
    assert find_divergences(days(3), [1, 2, 3], [None, None, None]) == []
    nan = float("nan")
    values = rsi(BULL, PERIOD)
    holes = list(BULL)
    holes[27] = nan
    assert find_divergences(days(len(BULL)), holes, values) == []
    with pytest.raises(ValueError):
        find_divergences(days(3), [1, 2, 3], [1, 2])


def test_the_newest_days_cannot_be_a_swing_yet():
    """A swing needs two closes after it, so cutting the series short removes the mark."""
    cut = BULL[:29]  # the second low is index 28, the last close is index 28
    assert find_divergences(days(len(cut)), cut, rsi(cut, PERIOD)) == []


def test_hover_text_names_the_kind_prices_and_rsi():
    """The hover line has the kind, both prices and both RSI values; other days add nothing."""
    found = find_divergences(days(len(BULL)), BULL, rsi(BULL, PERIOD))
    by_index = {d.second: d for d in found}
    text = describe_divergence(by_index, 28, "RSI 5")
    assert text.startswith("  Bullish divergence (price 89.00 below 90.00, RSI 5 11.6 above 0.0")
    assert describe_divergence(by_index, 27) == ""
    bear = find_divergences(days(len(BEAR)), BEAR, rsi(BEAR, PERIOD))
    assert "price 111.00 above 110.00" in describe_divergence({d.second: d for d in bear}, 28)


def test_the_choice_is_stored_and_read_tolerantly():
    """On/off and look-back are kept under the overlays; junk gives the defaults."""
    chosen = IndicatorSettings(divergence=DivergenceSetting(True, 30))
    data = chosen.to_dict()
    assert data["overlays"]["divergence"] == {"on": True, "lookback": 30}
    assert IndicatorSettings.from_dict(data).divergence == DivergenceSetting(True, 30)
    junk = IndicatorSettings.from_dict({"overlays": {"divergence": {"on": 1, "lookback": "x"}}})
    assert junk.divergence == DivergenceSetting(False, 20)
    assert IndicatorSettings.from_dict({"overlays": {"divergence": 5}}).divergence.on is False
    assert IndicatorSettings.from_dict(
        {"overlays": {"divergence": {"on": True, "lookback": 9999}}}).divergence.lookback == 100


def test_it_works_from_stored_bars_alone():
    """``bar_divergences`` needs only the bars; an empty history gives nothing."""
    bars = Bars.from_rows(make_rows(BULL))
    assert list(bar_divergences(bars, PERIOD, 20)) == [28]
    assert bar_divergences(Bars.from_rows([]), PERIOD, 20) == {}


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


def chart(closes=BULL, **kwargs):
    """Open a chart on the given closes with an RSI period of 5.

    :param closes: Closing prices.
    :param kwargs: Extra arguments for the window.
    :returns: The window.
    """
    from aexapp.chartdata import RsiSetting

    window = ChartWindow("A.AS", "Alpha", make_rows(closes), **kwargs)
    window.set_rsi(RsiSetting(False, PERIOD))
    return window


def test_the_box_draws_a_line_and_a_label_and_removes_them(qapp):
    """Ticking draws a dashed line and a name for the divergence, also with the RSI panel off."""
    window = chart()
    window.show()
    assert window.div_check.text() == "Divergence" and window.div_lookback.value() == 20
    window.div_check.setChecked(True)
    assert window.divergence.on and len(window._divergence_items) == 2
    assert not window.rsi.on
    window.show_bar(28)
    assert "Bullish divergence" in window.readout.text()
    window.show_bar(27)
    assert "divergence" not in window.readout.text()
    window.div_check.setChecked(False)
    assert window._divergence_items == []
    QApplication.processEvents()
    window.close()


def test_a_bearish_chart_gets_a_bearish_mark(qapp):
    """The mirrored prices show the bearish name in the hover line."""
    window = chart(BEAR)
    window.set_divergence(DivergenceSetting(True, 20))
    window.show_bar(28)
    assert "Bearish divergence" in window.readout.text()
    window.close()


def test_changing_the_lookback_or_the_rsi_period_redraws(qapp):
    """A short look-back removes the mark; a changed RSI period is used at once."""
    window = chart()
    window.set_divergence(DivergenceSetting(True, 20))
    assert len(window._divergence_marks) == 1
    window.div_lookback.setValue(10)
    assert window.divergence.lookback == 10 and window._divergence_marks == {}
    window.div_lookback.setValue(20)
    from aexapp.chartdata import RsiSetting

    window.set_rsi(RsiSetting(False, 14))
    assert window.rsi.period == 14
    window.set_rsi(RsiSetting(False, PERIOD))
    assert list(window._divergence_marks) == [28]
    window.close()


def test_a_chart_without_prices_has_disabled_controls(qapp):
    """No stored prices: the controls are disabled and setting the choice does not fail."""
    window = ChartWindow("A.AS", "Alpha", [])
    assert not window.div_check.isEnabled() and not window.div_lookback.isEnabled()
    window.set_divergence(DivergenceSetting(True, 20))
    window.close()


def test_the_choice_is_remembered_and_named_when_folded(qapp):
    """A second chart opens with the marks on, and the folded button names them."""
    store = Store()
    choice = IndicatorStore(load=store.load, save=store.save)
    first = chart(indicator_store=choice)
    first.set_divergence(DivergenceSetting(True, 25))
    assert store.saved.divergence == DivergenceSetting(True, 25)
    first.close()
    second = chart(indicator_store=choice)
    assert second.divergence == DivergenceSetting(True, 25)
    assert second.div_check.isChecked() and second.div_lookback.value() == 25
    assert "Divergence" in second.active_advanced()
    second.close()


def test_the_controls_are_in_the_tab_order_and_explained(qapp):
    """Both controls are reachable with Tab, and have the plain-language tips."""
    from aexapp.explanations import CONTROL_TIPS, explanation

    window = chart()
    chain = window.control_chain()
    assert window.div_check in chain and window.div_lookback in chain
    assert window.div_check.toolTip() == explanation("divergence").tip
    assert window.div_lookback.toolTip() == CONTROL_TIPS["div_lookback"]
    window.close()
