"""Tests for support and resistance, pivot points and Fibonacci levels (task 51)."""

import math
import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import (  # noqa: E402
    Bars,
    FibonacciSetting,
    IndicatorSettings,
    bar_fibonacci,
    bar_levels,
    bar_pivots,
    describe_levels,
)
from aexapp.levels import (  # noqa: E402
    RESISTANCE,
    SUPPORT,
    fibonacci,
    pivot_points,
    support_resistance,
    swing_points,
)
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow, IndicatorStore  # noqa: E402
from aexapp.ui.indicator_dialog import FibonacciDialog  # noqa: E402

START = date(2026, 1, 1)


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def waves(n=160):
    """Build ``n`` days of a price that swings between about 90 and 110.

    :param n: Number of days.
    :returns: ``(highs, lows, closes)``.
    """
    closes = [100 + 10 * math.sin(i / 6) + 0.4 * math.sin(i * 1.7) for i in range(n)]
    return [c + 0.5 for c in closes], [c - 0.5 for c in closes], closes


def make_rows(highs, lows, closes):
    """Build daily rows from highs, lows and closes.

    :param highs: Highest prices.
    :param lows: Lowest prices.
    :param closes: Closing prices.
    :returns: The rows, oldest first.
    """
    return [PriceRow("A.AS", START + timedelta(days=i), c, h, low, c, c, 1000)
            for i, (h, low, c) in enumerate(zip(highs, lows, closes, strict=True))]


def test_swings_are_found_in_a_hand_made_series():
    """A zig-zag has its swing high on day 3 and its swing low on day 7 (window 2)."""
    highs = [1, 2, 3, 5, 3, 2, 1, 1.5, 2, 3, 4]
    lows = [0.5, 1.5, 2.5, 4.5, 2.5, 1.5, 0.5, 0.2, 1.5, 2.5, 3.5]
    top, bottom = swing_points(highs, lows, window=2)
    assert top == [3] and bottom == [7]


def test_swing_edges_plateaus_and_gaps():
    """The first and last days are never swings, a plateau gives its first day, a gap skips."""
    assert swing_points([5, 1, 1, 1, 5], [5, 1, 1, 1, 5], 2) == ([], [])
    top, _ = swing_points([1, 2, 5, 5, 2, 1, 1], [0] * 7, 2)
    assert top == [2]
    top, _ = swing_points([1, 2, 5, None, 2, 1, 1], [0] * 7, 2)
    assert top == []
    with pytest.raises(ValueError):
        swing_points([1], [1], 0)
    with pytest.raises(ValueError):
        swing_points([1, 2], [1], 1)


def test_nearby_swings_become_one_level_with_the_nearest_kept():
    """Tops at 110.0 and 110.5 are one resistance with two touches; the close sets the side."""
    highs = [100, 104, 110, 104, 100, 98, 99, 104, 110.5, 104, 100, 96, 97, 98, 97]
    lows = [h - 2 for h in highs]
    closes = [h - 1 for h in highs]
    found = support_resistance(highs, lows, closes, window=2, lookback=50)
    top = [item for item in found if item.kind == RESISTANCE][0]
    assert top.price == pytest.approx(110.25) and top.touches == 2
    assert all(item.kind == SUPPORT for item in found if item.price <= closes[-1])
    assert [item.price for item in found] == sorted((i.price for i in found), reverse=True)


def test_only_the_nearest_levels_and_recent_swings_count():
    """per_side caps each side and swings older than the lookback are ignored."""
    highs, lows, closes = waves(200)
    many = support_resistance(highs, lows, closes, tolerance=0.001, per_side=10)
    few = support_resistance(highs, lows, closes, tolerance=0.001, per_side=1)
    assert len([i for i in few if i.kind == RESISTANCE]) <= 1
    assert len([i for i in few if i.kind == SUPPORT]) <= 1
    assert len(many) > len(few)
    assert support_resistance(highs, lows, closes, lookback=3) == []


def test_levels_are_empty_without_data_and_bad_input_raises():
    """No close, a short series or inconsistent lists give no levels or ValueError."""
    assert support_resistance([], [], []) == []
    assert support_resistance([1, 2], [1, 2], [None, None]) == []
    assert support_resistance([1, 2, 3], [1, 2, 3], [1, 2, 3]) == []
    with pytest.raises(ValueError):
        support_resistance([1], [1, 2], [1])
    with pytest.raises(ValueError):
        support_resistance([1], [1], [1], per_side=0)


def test_pivot_points_checked_by_hand():
    """High 110, low 100, close 105: PP 105, R1 110, S1 100, R2 115, S2 95."""
    assert pivot_points(110, 100, 105) == (
        ("R2", 115.0), ("R1", 110.0), ("PP", 105.0), ("S1", 100.0), ("S2", 95.0))
    out = dict(pivot_points(12, 9, 10) or ())
    pp = 31 / 3
    assert out["PP"] == pytest.approx(pp)
    assert out["R1"] == pytest.approx(2 * pp - 9) and out["S1"] == pytest.approx(2 * pp - 12)
    assert pivot_points(None, 1, 1) is None and pivot_points(1, float("nan"), 1) is None


def test_fibonacci_after_a_fall_counts_up_from_the_low():
    """High 120 on day 1, low 100 on day 4: levels 107.64, 110 and 112.36."""
    highs = [110, 120, 115, 108, 105]
    lows = [105, 112, 106, 101, 100]
    swing = fibonacci(highs, lows, 0, 4)
    assert (swing.high_index, swing.low_index) == (1, 4)
    assert [round(price, 2) for _, price in swing.levels] == [107.64, 110.0, 112.36]
    assert [ratio for ratio, _ in swing.levels] == [0.382, 0.5, 0.618]


def test_fibonacci_after_a_rise_counts_down_from_the_high():
    """Low 100 on day 0, high 120 on day 3: levels 112.36, 110 and 107.64."""
    highs = [105, 108, 115, 120, 118]
    lows = [100, 103, 107, 114, 112]
    swing = fibonacci(highs, lows, 0, 4)
    assert (swing.low_index, swing.high_index) == (0, 3)
    assert [round(price, 2) for _, price in swing.levels] == [112.36, 110.0, 107.64]


def test_fibonacci_range_limits_and_failures():
    """Only the chosen days count; too few days, a flat range or bad lists give None or raise."""
    highs = [200, 110, 120, 115, 50]
    lows = [190, 100, 112, 106, 40]
    inner = fibonacci(highs, lows, 1, 3)
    assert (inner.high, inner.low) == (120, 100)
    assert fibonacci(highs, lows, 2, 2) is None
    assert fibonacci([5, 5], [5, 5], 0, 1) is None
    assert fibonacci(highs, lows, -10, 99).high == 200
    assert fibonacci([None, 3], [None, 2], 0, 1) is None
    with pytest.raises(ValueError):
        fibonacci([1], [1, 2], 0, 1)


def test_setting_orders_days_and_round_trips_through_the_file():
    """Two days are put in order, one day alone is dropped and damaged values mean automatic."""
    a, b = date(2026, 2, 1), date(2026, 3, 1)
    assert FibonacciSetting(True, b, a) == FibonacciSetting(True, a, b)
    assert not FibonacciSetting(True, a, None).manual
    chosen = IndicatorSettings(support=True, pivots=True, fibonacci=FibonacciSetting(True, a, b))
    data = chosen.to_dict()
    assert data["overlays"]["fibonacci"] == {"on": True, "start": "2026-02-01",
                                             "end": "2026-03-01"}
    assert IndicatorSettings.from_dict(data) == chosen
    junk = IndicatorSettings.from_dict({"overlays": {
        "support": {"on": "x"}, "pivots": 5,
        "fibonacci": {"on": True, "start": "nonsense", "end": 7}}})
    assert junk.support is False and junk.pivots is False
    assert junk.fibonacci == FibonacciSetting(True)


def test_bars_wrappers():
    """The chart helpers use the stored bars and the chosen days."""
    highs, lows, closes = waves()
    bars = Bars.from_rows(make_rows(highs, lows, closes))
    assert bar_levels(bars) and all(i.kind in (SUPPORT, RESISTANCE) for i in bar_levels(bars))
    names = [name for name, _ in bar_pivots(bars)]
    assert names == ["R2", "R1", "PP", "S1", "S2"]
    assert dict(bar_pivots(bars))["PP"] == pytest.approx((highs[-1] + lows[-1] + closes[-1]) / 3)
    auto = bar_fibonacci(bars, FibonacciSetting(True))
    assert auto.high == max(highs[-120:]) and auto.low == min(lows[-120:])
    chosen = bar_fibonacci(bars, FibonacciSetting(True, START + timedelta(days=10),
                                                   START + timedelta(days=30)))
    assert chosen.high == max(highs[10:31]) and chosen.low == min(lows[10:31])
    empty = Bars.from_rows([])
    assert bar_levels(empty) == [] and bar_pivots(empty) == ()
    assert bar_fibonacci(empty, FibonacciSetting(True)) is None


def test_the_words_for_a_screen_reader():
    """The levels are written out; nothing drawn gives an empty text."""
    swing = fibonacci([110, 120, 115, 108, 105], [105, 112, 106, 101, 100], 0, 4)
    found = support_resistance(*[[1, 4, 9, 4, 1, 4, 9, 4, 1]] * 3, window=2)
    text = describe_levels(found, (("PP", 105.0),), swing)
    assert "Pivot points PP 105.00" in text and "Fibonacci 38.2% 107.64" in text
    assert describe_levels([], (), None) == ""


def chart(**kwargs):
    """Open a chart on a swinging price.

    :param kwargs: Extra arguments for the window.
    :returns: The window.
    """
    return ChartWindow("A.AS", "Alpha", make_rows(*waves()), **kwargs)


def lines(window, items):
    """Return the prices of the level lines of one kind.

    :param window: The chart.
    :param items: The window's list of lines.
    :returns: The prices.
    """
    assert all(item in window.price_plot.items for item in items)
    return sorted(item.value() for item in items)


def test_each_kind_is_toggled_on_its_own(qapp):
    """Support, pivot points and Fibonacci appear and disappear independently."""
    window = chart()
    window.show()
    assert not (window._support_items or window._pivot_items or window._fib_items)
    window.support_check.setChecked(True)
    assert window._support_items and not window._pivot_items and not window._fib_items
    window.pivot_check.setChecked(True)
    window.fib_check.setChecked(True)
    assert len(window._pivot_items) == 5 and len(window._fib_items) == 3
    window.support_check.setChecked(False)
    assert not window._support_items and window._pivot_items and window._fib_items
    window.pivot_check.setChecked(False)
    assert not window._pivot_items and len(window._fib_items) == 3
    window.fib_check.setChecked(False)
    assert not window._fib_items
    window.close()


def test_levels_are_drawn_at_the_computed_prices_with_labels(qapp):
    """The lines sit at the levels, and every label holds the price."""
    window = chart()
    window.show()
    window.support_check.setChecked(True)
    window.pivot_check.setChecked(True)
    window.fib_check.setChecked(True)
    want = sorted(i.price for i in bar_levels(window.bars))
    assert lines(window, window._support_items) == pytest.approx(want)
    pivots = dict(bar_pivots(window.bars))
    assert lines(window, window._pivot_items) == pytest.approx(sorted(pivots.values()))
    assert lines(window, window._fib_items) == pytest.approx(
        sorted(p for _, p in bar_fibonacci(window.bars, FibonacciSetting(True)).levels))
    for item in window._support_items + window._pivot_items + window._fib_items:
        assert f"{item.value():.2f}" in item.label.textItem.toPlainText()
    words = {item.label.textItem.toPlainText().split()[0] for item in window._support_items}
    assert words <= {"Support", "Resistance"}
    assert {i.label.textItem.toPlainText().split()[0] for i in window._pivot_items} == {
        "R2", "R1", "PP", "S1", "S2"}
    window.close()


def test_support_is_below_and_resistance_above_the_last_close(qapp):
    """Each support line is at or below the last close and each resistance line above it."""
    window = chart()
    window.support_check.setChecked(True)
    last = float(window.bars.close[-1])
    for item in window._support_items:
        text = item.label.textItem.toPlainText()
        assert (item.value() <= last) == text.startswith("Support")
    window.close()


def test_the_lines_use_different_styles(qapp):
    """The kinds differ by line style as well as colour."""
    from PySide6.QtCore import Qt

    window = chart()
    window.support_check.setChecked(True)
    window.pivot_check.setChecked(True)
    window.fib_check.setChecked(True)
    assert {i.pen.style() for i in window._support_items} == {Qt.DashLine}
    assert {i.pen.style() for i in window._pivot_items} == {Qt.DotLine}
    assert {i.pen.style() for i in window._fib_items} == {Qt.DashDotLine}
    window.close()


def test_levels_do_not_stretch_the_price_scale(qapp):
    """A level far from the candles does not change the visible price range."""
    window = chart()
    window.show()
    before = window.price_plot.viewRange()[1]
    window.fib_check.setChecked(True)
    window.set_fibonacci(FibonacciSetting(True, START, START + timedelta(days=3)))
    assert window.price_plot.viewRange()[1] == pytest.approx(before)
    window.close()


def test_the_accessible_description_names_the_levels(qapp):
    """Screen reader users get the levels as words, and they go away with the lines."""
    window = chart()
    base = window.glw.accessibleDescription()
    window.pivot_check.setChecked(True)
    assert "Price levels: Pivot points R2" in window.glw.accessibleDescription()
    window.pivot_check.setChecked(False)
    assert window.glw.accessibleDescription() == base
    window.close()


def test_the_dialog_chooses_the_swing(qapp, monkeypatch):
    """The dialog gives automatic or chosen days; OK applies it and Cancel does not."""
    first, last = START, START + timedelta(days=159)
    dialog = FibonacciDialog(FibonacciSetting(), first, last)
    assert not dialog.start.isEnabled()
    dialog.on_box.setChecked(True)
    assert dialog.setting() == FibonacciSetting(True)
    dialog.manual_box.setChecked(True)
    assert dialog.start.isEnabled()
    dialog.start.setDate(dialog.start.date().addDays(20))
    dialog.end.setDate(dialog.end.date().addDays(-40))
    assert dialog.setting() == FibonacciSetting(
        True, START + timedelta(days=20), START + timedelta(days=119))
    window = chart()
    monkeypatch.setattr(FibonacciDialog, "exec", lambda self: FibonacciDialog.Rejected)
    window.edit_fibonacci()
    assert window.fibonacci == FibonacciSetting()

    def accept(self):
        self.on_box.setChecked(True)
        self.manual_box.setChecked(True)
        self.start.setDate(self.start.date().addDays(30))
        return FibonacciDialog.Accepted

    monkeypatch.setattr(FibonacciDialog, "exec", accept)
    window.edit_fibonacci()
    assert window.fibonacci.on and window.fibonacci.start == START + timedelta(days=30)
    assert window.fib_check.isChecked() and len(window._fib_items) == 3
    window.close()


def test_a_chart_without_prices_has_disabled_controls(qapp):
    """No stored prices: the controls are disabled and setting the choice does not fail."""
    window = ChartWindow("A.AS", "Alpha", [])
    for widget in (window.support_check, window.pivot_check, window.fib_check,
                   window.fib_button):
        assert not widget.isEnabled()
    window.set_support(True)
    window.set_pivots(True)
    window.set_fibonacci(FibonacciSetting(True))
    window.edit_fibonacci()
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
    """A second chart opens with the lines drawn, and the folded button names them."""
    store = Store()
    choice = IndicatorStore(load=store.load, save=store.save)
    first = chart(indicator_store=choice)
    first.set_support(True)
    first.set_pivots(True)
    first.set_fibonacci(FibonacciSetting(True, START, START + timedelta(days=50)))
    assert store.saved.support and store.saved.pivots and store.saved.fibonacci.manual
    first.close()
    second = chart(indicator_store=choice)
    assert second._support_items and len(second._pivot_items) == 5 and second._fib_items
    assert second.fibonacci.end == START + timedelta(days=50)
    assert {"Support", "Pivots", "Fibonacci"} <= set(second.active_advanced())
    second.close()


def test_the_controls_are_in_the_tab_order_and_explained(qapp):
    """The boxes and the button are reachable with Tab and the boxes have their tips."""
    from aexapp.explanations import explanation

    window = chart()
    chain = window.control_chain()
    for widget in (window.support_check, window.pivot_check, window.fib_check,
                   window.fib_button):
        assert widget in chain
    assert window.support_check.toolTip() == explanation("support").tip
    assert window.pivot_check.toolTip() == explanation("pivots").tip
    assert window.fib_check.toolTip() == explanation("fibonacci").tip
    window.close()
