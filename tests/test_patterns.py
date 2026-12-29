"""Tests for the candlestick pattern marks (task 53)."""

import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import Bars, IndicatorSettings, bar_patterns  # noqa: E402
from aexapp.patterns import (  # noqa: E402
    BEARISH_ENGULFING,
    BULLISH_ENGULFING,
    DOJI,
    HAMMER,
    HANGING_MAN,
    SHOOTING_STAR,
    describe_pattern,
    find_patterns,
)
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow, IndicatorStore  # noqa: E402

START = date(2026, 1, 5)

#: Six days before a candle, each closing lower than the one before (a fall).
FALL = [(c + 0.3, c + 0.4, c - 0.1, c) for c in (20, 19, 18, 17, 16, 15)]
#: Six days each closing higher than the one before (a rise).
RISE = [(c - 0.3, c + 0.1, c - 0.4, c) for c in (10, 11, 12, 13, 14, 15)]
#: A small body at the top of a long lower shadow: a hammer after a fall, a hanging man after
#: a rise.
HAMMER_SHAPE = (14.6, 15.1, 13.0, 15.0)
#: A small body at the bottom of a long upper shadow: a shooting star after a rise.
STAR_SHAPE = (15.2, 17.3, 15.1, 15.6)


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def days(n):
    """Return ``n`` consecutive dates.

    :param n: How many.
    :returns: The dates.
    """
    return [START + timedelta(days=i) for i in range(n)]


def kinds(candles):
    """Find the patterns in candles given as ``(open, high, low, close)``.

    :param candles: The bars, oldest first.
    :returns: A dictionary from bar index to the kind found.
    """
    o, h, low, c = (list(column) for column in zip(*candles, strict=True))
    return {p.index: p.kind for p in find_patterns(days(len(candles)), o, h, low, c)}


def test_a_doji_has_almost_no_body():
    """Open 10, close 10.1 over a range of 2: the body is 5% of the range."""
    assert kinds([(10, 11, 9, 10.1)]) == {0: DOJI}
    assert kinds([(10, 11, 9, 10.5)]) == {}  # a body of 25% with shadows both ways is no name


def test_a_hammer_follows_a_fall_and_a_hanging_man_a_rise():
    """The same shape gets its name from the days before it; with no trend it has none."""
    assert kinds(FALL + [HAMMER_SHAPE])[6] == HAMMER
    assert kinds(RISE + [HAMMER_SHAPE])[6] == HANGING_MAN
    flat = [(15, 15.1, 14.9, 15)] * 6
    assert 6 not in kinds(flat + [HAMMER_SHAPE])


def test_a_shooting_star_follows_a_rise_only():
    """A long upper shadow over a small body is a shooting star after a rise."""
    assert kinds(RISE + [STAR_SHAPE])[6] == SHOOTING_STAR
    assert 6 not in kinds(FALL + [STAR_SHAPE])


def test_the_shape_rules_are_strict():
    """A shadow shorter than twice the body, or a long opposite shadow, is not a hammer."""
    short = (14.6, 15.1, 14.0, 15.0)  # lower shadow 0.6 is less than twice the body of 0.4
    assert 6 not in kinds(FALL + [short])
    two_sided = (14.6, 16.5, 13.0, 15.0)  # upper shadow 1.5 is longer than the body
    assert 6 not in kinds(FALL + [two_sided])
    big_body = (13.5, 15.2, 13.0, 15.0)  # body 1.5 of a range of 2.2 is not small
    assert 6 not in kinds(FALL + [big_body])


def test_engulfing_needs_the_second_body_to_cover_the_first():
    """A rising day over the whole body of a falling day is bullish engulfing, and mirrored."""
    assert kinds([(12, 12.2, 10.8, 11), (10.8, 12.4, 10.7, 12.3)]) == {1: BULLISH_ENGULFING}
    assert kinds([(11, 12.2, 10.8, 12), (12.2, 12.3, 10.6, 10.8)]) == {1: BEARISH_ENGULFING}
    assert kinds([(12, 12.2, 10.8, 11), (10.9, 12.4, 10.7, 11.9)]) == {}  # closes below 12
    assert kinds([(12, 12.2, 10.8, 11), (11.5, 12.4, 10.7, 12.3)]) == {}  # opens above 11
    assert kinds([(12, 12.2, 10.8, 11), (11, 12.2, 10.8, 12)]) == {}  # equal bodies


def test_a_candle_gets_one_name_and_engulfing_comes_first():
    """An engulfing day is named so even when its shape would fit a single-candle pattern."""
    prev = (12, 12.2, 10.8, 11)
    today = (10.9, 15.0, 10.0, 12.2)  # small-ish body with a long upper shadow after a fall
    found = kinds(FALL[:-1] + [prev, today])
    assert found[6] == BULLISH_ENGULFING


def test_bad_days_are_skipped_and_lengths_must_match():
    """Missing prices and a flat range give nothing; unequal lists raise."""
    assert kinds([(10, 10, 10, 10)]) == {}
    out = find_patterns(days(2), [10, None], [11, 11], [9, 9], [10.1, 10.1])
    assert [p.index for p in out] == [0]
    out = find_patterns(days(1), [10], [11], [9], [float("nan")])
    assert out == []
    assert find_patterns([], [], [], [], []) == []
    with pytest.raises(ValueError):
        find_patterns(days(2), [1], [1], [1], [1])


def test_names_biases_and_hover_text():
    """Each kind has a name and a lean, and the hover text gives both."""
    found = find_patterns(days(7), *(list(c) for c in zip(*(FALL + [HAMMER_SHAPE]),
                                                          strict=True)))
    by_index = {p.index: p for p in found}
    assert by_index[6].name == "Hammer" and by_index[6].bias == "bullish"
    assert describe_pattern(by_index, 6) == "  Hammer (bullish)"
    assert describe_pattern(by_index, 3) == ""
    doji = find_patterns(days(1), [10], [11], [9], [10.1])[0]
    assert (doji.name, doji.bias) == ("Doji", "neutral")
    assert describe_pattern({0: doji}, 0) == "  Doji (neutral)"


#: A fall, a hammer (6), a doji (7), a falling day (8) and a bullish engulfing day (9).
CANDLES = FALL + [HAMMER_SHAPE, (15, 16, 14, 15.1), (12, 12.2, 10.8, 11),
                  (10.8, 12.4, 10.7, 12.3)]


def make_rows(candles=CANDLES):
    """Build daily rows from ``(open, high, low, close)`` candles.

    :param candles: The candles, oldest first.
    :returns: The rows, oldest first.
    """
    return [PriceRow("A.AS", d, o, h, low, c, c, 1000)
            for d, (o, h, low, c) in zip(days(len(candles)), candles, strict=True)]


def test_the_chart_data_finds_the_patterns_from_stored_bars():
    """``bar_patterns`` works on the bars alone, keyed by index."""
    found = bar_patterns(Bars.from_rows(make_rows()))
    assert {i: p.kind for i, p in found.items()} == {
        6: HAMMER, 7: DOJI, 9: BULLISH_ENGULFING}
    assert bar_patterns(Bars.from_rows([])) == {}


def test_the_choice_is_stored_with_the_overlays_and_read_tolerantly():
    """Patterns are stored under ``overlays``; junk gives off."""
    data = IndicatorSettings(patterns=True).to_dict()
    assert data["overlays"]["patterns"] == {"on": True}
    assert IndicatorSettings.from_dict(data).patterns is True
    assert IndicatorSettings.from_dict({"overlays": {"patterns": {"on": "yes"}}}).patterns is False
    assert IndicatorSettings.from_dict({}).patterns is False


def test_ticking_draws_one_marker_group_per_lean_and_unticking_removes_them(qapp):
    """A hammer and an engulfing day are bullish, the doji neutral: two groups, none bearish."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.show()
    assert window._pattern_items == [] and window._pattern_marks == {}
    window.pattern_check.setChecked(True)
    assert len(window._pattern_items) == 2
    assert sorted(window._pattern_marks) == [6, 7, 9]
    up = window._pattern_items[0].getData()
    assert len(up[0]) == 2 and up[1][0] < window.bars.low[6]  # below the candle
    neutral = window._pattern_items[1].getData()
    assert neutral[1][0] > window.bars.high[7]  # a doji is marked above
    window.pattern_check.setChecked(False)
    assert window._pattern_items == [] and window._pattern_marks == {}
    window.close()


def test_the_hover_line_names_the_pattern(qapp):
    """The read-out ends with the pattern on its day and says nothing on other days."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.show()
    window.set_patterns(True)
    window.show_bar(6)
    assert "Hammer (bullish)" in window.readout.text()
    window.show_bar(9)
    assert "Bullish engulfing (bullish)" in window.readout.text()
    window.show_bar(3)
    assert "bullish)" not in window.readout.text()
    window.close()


def test_a_chart_without_prices_has_a_disabled_box(qapp):
    """No stored prices: the box is disabled and setting the choice does not fail."""
    window = ChartWindow("A.AS", "Alpha", [])
    assert not window.pattern_check.isEnabled()
    window.set_patterns(True)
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
    """A second chart opens with the marks on, and the folded button names them."""
    store = Store()
    choice = IndicatorStore(load=store.load, save=store.save)
    first = ChartWindow("A.AS", "Alpha", make_rows(), indicator_store=choice)
    first.set_patterns(True)
    assert store.saved.patterns is True
    first.close()
    second = ChartWindow("A.AS", "Alpha", make_rows(), indicator_store=choice)
    assert second.patterns and len(second._pattern_items) == 2
    assert "Patterns" in second.active_advanced()
    second.close()


def test_the_box_is_in_the_tab_order_and_explained(qapp):
    """The box is reachable with Tab and has the plain-language tip."""
    from aexapp.explanations import explanation

    window = ChartWindow("A.AS", "Alpha", make_rows())
    assert window.pattern_check in window.control_chain()
    assert window.pattern_check.toolTip() == explanation("patterns").tip
    window.close()
