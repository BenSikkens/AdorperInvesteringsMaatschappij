"""Tests for the opening gap marks (task 54)."""

import os
from datetime import date, timedelta

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import Bars, IndicatorSettings, bar_gaps  # noqa: E402
from aexapp.gaps import DOWN, UP, describe_gap, find_gaps  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402

START = date(2026, 1, 5)
#: Day 1 opens above day 0's high (gap up), day 3 below day 2's low (gap down), day 4 touches
#: day 3's low exactly (no gap), day 5 opens inside the range.
OPENS = [10.0, 11.5, 11.5, 9.0, 8.0, 8.4]
HIGHS = [11.0, 12.0, 11.8, 9.6, 8.8, 9.0]
LOWS = [9.5, 11.2, 10.5, 8.0, 7.5, 8.2]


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


def make_rows(opens=OPENS, highs=HIGHS, lows=LOWS):
    """Build daily rows from opens, highs and lows, closing at the open.

    :param opens: Opening prices.
    :param highs: Highest prices.
    :param lows: Lowest prices.
    :returns: The rows, oldest first.
    """
    return [PriceRow("A.AS", d, o, h, low, o, o, 1000)
            for d, o, h, low in zip(days(len(opens)), opens, highs, lows, strict=True)]


def test_a_gap_up_opens_above_the_previous_high():
    """Day 1 opens at 11.5, above 11.0: a gap up of 4.5% of that high."""
    found = find_gaps(days(6), OPENS, HIGHS, LOWS)
    up = found[0]
    assert (up.kind, up.index, up.edge, up.open) == (UP, 1, 11.0, 11.5)
    assert up.percent == pytest.approx(0.5 / 11.0 * 100)
    assert up.name == "Gap up"


def test_a_gap_down_opens_below_the_previous_low():
    """Day 3 opens at 9.0, below 10.5: a gap down of 14.3% of that low."""
    down = [g for g in find_gaps(days(6), OPENS, HIGHS, LOWS) if g.kind == DOWN]
    assert [g.index for g in down] == [3]
    assert down[0].percent == pytest.approx(1.5 / 10.5 * 100)
    assert down[0].name == "Gap down"


def test_touching_or_staying_inside_the_range_is_no_gap():
    """Opening exactly on the previous high or low, or inside the range, is not a gap."""
    assert [g.index for g in find_gaps(days(6), OPENS, HIGHS, LOWS)] == [1, 3]
    assert find_gaps(days(2), [10, 11.0], [11.0, 12], [9, 10]) == []
    assert find_gaps(days(2), [10, 9.0], [11, 12], [9.0, 8]) == []


def test_missing_prices_and_short_histories_are_skipped():
    """Nothing, one bar, or a missing price never raises and never makes a gap."""
    assert find_gaps([], [], [], []) == []
    assert find_gaps(days(1), [1.0], [2.0], [0.5]) == []
    nan = float("nan")
    assert find_gaps(days(3), [10, None, 20], [11, nan, nan], [9, nan, nan]) == []
    assert find_gaps(days(2), [10, nan], [11, 12], [9, 10]) == []
    assert find_gaps(days(2), [10, 5], [11, 12], [0, 10]) == []
    with pytest.raises(ValueError):
        find_gaps(days(3), [1, 2], [1, 2, 3], [1, 2, 3])


def test_a_zero_previous_price_gives_no_division_by_zero():
    """A previous high of 0 cannot make a percentage, so no gap is reported."""
    assert find_gaps(days(2), [0, 1.0], [0, 2], [0, 0.5]) == []


def test_hover_text_gives_the_size_in_percent():
    """The hover line names the gap, its size and both prices; other days add nothing."""
    gaps = {g.index: g for g in find_gaps(days(6), OPENS, HIGHS, LOWS)}
    assert describe_gap(gaps, 1) == "  Gap up 4.5% (open 11.50, previous high 11.00)"
    assert describe_gap(gaps, 3) == "  Gap down 14.3% (open 9.00, previous low 10.50)"
    assert describe_gap(gaps, 2) == ""
    assert describe_gap({}, 0) == ""


def test_the_gaps_come_from_stored_bars_without_the_network():
    """``bar_gaps`` works on the stored rows alone, and an empty history gives nothing."""
    bars = Bars.from_rows(make_rows())
    assert sorted(bar_gaps(bars)) == [1, 3]
    assert bar_gaps(Bars.from_rows([])) == {}


def test_the_choice_is_stored_and_read_tolerantly():
    """The on/off value is kept under the overlays; junk means off."""
    chosen = IndicatorSettings(gaps=True)
    data = chosen.to_dict()
    assert data["overlays"]["gaps"] == {"on": True}
    assert IndicatorSettings.from_dict(data).gaps is True
    assert IndicatorSettings.from_dict({"overlays": {"gaps": {"on": "yes"}}}).gaps is False
    assert IndicatorSettings.from_dict({"overlays": {"gaps": 5}}).gaps is False
    assert IndicatorSettings().gaps is False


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


def test_the_checkbox_draws_and_removes_the_gap_boxes(qapp):
    """Ticking the box draws one box item per kind of gap; unticking removes them."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.show()
    assert window.gap_check.text() == "Opening gaps"
    assert not window._gap_items
    window.gap_check.setChecked(True)
    assert window.gaps and len(window._gap_items) == 2
    assert all(item in window.price_plot.items for item in window._gap_items)
    window.gap_check.setChecked(False)
    assert not window._gap_items and not window.gaps
    QApplication.processEvents()
    window.close()


def test_the_hover_line_shows_the_gap_size(qapp):
    """On a gap day the read-out names the gap with its percentage; on others it does not."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.show()
    window.show_bar(1)
    assert "Gap" not in window.readout.text()
    window.set_gaps(True)
    window.show_bar(1)
    assert "Gap up 4.5%" in window.readout.text()
    window.show_bar(2)
    assert "Gap" not in window.readout.text()
    window.close()


def test_a_chart_without_gaps_still_works_when_ticked(qapp):
    """A history without any gap draws nothing and does not fail."""
    flat = make_rows([10, 10, 10], [11, 11, 11], [9, 9, 9])
    window = ChartWindow("A.AS", "Alpha", flat)
    window.set_gaps(True)
    assert window._gap_items == [] and window.gaps
    window.close()


def test_a_chart_without_prices_has_a_disabled_box(qapp):
    """No stored prices: the box is there but disabled, and setting it does not fail."""
    window = ChartWindow("A.AS", "Alpha", [])
    assert not window.gap_check.isEnabled()
    window.set_gaps(True)
    window.close()


def test_the_choice_is_remembered_between_charts(qapp):
    """A second chart opens with the gaps on and names them in the folded button."""
    from aexapp.ui.chart_window import IndicatorStore

    store = Store()
    choice = IndicatorStore(load=store.load, save=store.save)
    first = ChartWindow("A.AS", "Alpha", make_rows(), indicator_store=choice)
    first.set_gaps(True)
    assert store.saved.gaps is True
    first.close()
    second = ChartWindow("A.AS", "Alpha", make_rows(), indicator_store=choice)
    assert second.gaps and second.gap_check.isChecked()
    assert "Gaps" in second.active_advanced()
    assert len(second._gap_items) == 2
    second.close()


def test_the_checkbox_is_in_the_tab_order_and_explained(qapp):
    """The box is reachable with Tab and has the plain-language tip as its tooltip."""
    from aexapp.explanations import explanation

    window = ChartWindow("A.AS", "Alpha", make_rows())
    assert window.gap_check in window.control_chain()
    assert window.gap_check.toolTip() == explanation("gaps").tip
    assert np.isfinite(window.bars.open).all()
    window.close()
