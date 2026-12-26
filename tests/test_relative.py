"""Tests for relative strength against the AEX: the calculation, the watchlist and the chart."""

import os
from datetime import date, timedelta

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import Bars, rebase  # noqa: E402
from aexapp.relative import (  # noqa: E402
    describe_relative,
    relative_performance,
    relative_strength_lines,
)
from aexapp.repository import Instrument, PriceRepository, PriceRow  # noqa: E402
from aexapp.ui.compare_window import CompareWindow  # noqa: E402
from aexapp.ui.watchlist_model import (  # noqa: E402
    SORT_ROLE,
    WatchlistModel,
    WatchlistSortProxy,
)
from aexapp.watchlist import build_watchlist  # noqa: E402

END = date(2026, 12, 24)


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def daily(first, closes):
    """Return ``{date: close}`` with one close per calendar day ending on ``END``."""
    start = END - timedelta(days=len(closes) - 1) if first is None else first
    return {start + timedelta(days=i): c for i, c in enumerate(closes)}


def flat_then(closes_total, start_value, end_value):
    """Closes of ``closes_total`` days, going in a straight line from start to end value."""
    return list(np.linspace(start_value, end_value, closes_total))


def test_outperforming_is_positive_and_matches_the_line_end():
    """Stock +10% while the AEX +4% gives 1.10 / 1.04 - 1 = +5.77%."""
    stock = daily(None, flat_then(40, 100.0, 110.0))
    ref = daily(None, flat_then(40, 1000.0, 1040.0))
    rel = relative_performance(stock, ref, "1M")
    ratio = (1 + rel.stock_pct / 100) / (1 + rel.ref_pct / 100)
    assert rel.pct == pytest.approx((ratio - 1) * 100)
    assert rel.stock_pct > rel.ref_pct > 0 and rel.pct > 0


def test_exact_example_over_one_month():
    """With known end points the figures are exactly the formula."""
    stock = {date(2026, 11, 24): 100.0, date(2026, 12, 24): 110.0}
    ref = {date(2026, 11, 24): 1000.0, date(2026, 12, 24): 1040.0}
    rel = relative_performance(stock, ref, "1M")
    assert rel.stock_pct == pytest.approx(10.0)
    assert rel.ref_pct == pytest.approx(4.0)
    assert rel.pct == pytest.approx((1.10 / 1.04 - 1) * 100)
    assert (rel.start, rel.end) == (date(2026, 11, 24), END)


def test_lagging_the_index_is_negative_even_when_the_stock_rose():
    """Rising 2% while the AEX rises 6% is worse than the index."""
    stock = {date(2026, 11, 24): 100.0, END: 102.0}
    ref = {date(2026, 11, 24): 1000.0, END: 1060.0}
    rel = relative_performance(stock, ref, "1M")
    assert rel.stock_pct > 0 and rel.pct < 0


def test_the_same_move_as_the_index_is_zero():
    """A stock that moves exactly like the AEX has no relative change."""
    stock = {date(2026, 11, 24): 50.0, END: 55.0}
    ref = {date(2026, 11, 24): 1000.0, END: 1100.0}
    assert relative_performance(stock, ref, "1M").pct == pytest.approx(0.0)


def test_a_period_needs_enough_history():
    """A stock listed 10 days ago has no 1M, 3M or 1Y figure instead of a shorter one."""
    stock = daily(None, [10.0 + i for i in range(10)])
    ref = daily(None, [1000.0 + i for i in range(300)])
    for label in ("1M", "3M", "1Y"):
        assert relative_performance(stock, ref, label) is None


def test_the_first_day_may_be_a_few_days_after_the_start():
    """A weekend or holiday at the start of the period does not lose the figure."""
    # The month before 2026-12-24 starts on 2026-11-24; the first stored day is 3 days later.
    stock = {date(2026, 11, 27): 100.0, END: 105.0}
    ref = {date(2026, 11, 27): 1000.0, END: 1010.0}
    assert relative_performance(stock, ref, "1M") is not None


def test_only_common_days_count():
    """Days one of them lacks are ignored; the comparison uses the last common day."""
    stock = {date(2026, 11, 24): 100.0, date(2026, 12, 23): 108.0, END: 999.0}
    ref = {date(2026, 11, 24): 1000.0, date(2026, 12, 23): 1020.0}
    rel = relative_performance(stock, ref, "1M")
    assert rel.end == date(2026, 12, 23)
    assert rel.stock_pct == pytest.approx(8.0)


@pytest.mark.parametrize("stock", [{}, {END: 5.0}, {date(2026, 11, 24): 0.0, END: 5.0}])
def test_unusable_data_gives_nothing(stock):
    """No data, one day, or a zero close give no figure, never an error."""
    ref = {date(2026, 11, 24): 1000.0, END: 1010.0}
    assert relative_performance(stock, ref, "1M") is None


def test_the_words_say_better_or_worse():
    """The description names both moves and the verdict in plain words."""
    rel = relative_performance(
        {date(2026, 11, 24): 100.0, END: 110.0}, {date(2026, 11, 24): 1000.0, END: 1040.0}, "1M")
    text = describe_relative("Alpha", "1M", rel)
    assert text.startswith("Alpha rose 10.00% over 1M, the AEX rose 4.00%:")
    assert "better than the AEX" in text
    worse = relative_performance(
        {date(2026, 11, 24): 100.0, END: 90.0}, {date(2026, 11, 24): 1000.0, END: 1040.0}, "1M")
    assert "Alpha fell 10.00%" in describe_relative("Alpha", "1M", worse)
    assert "worse than the AEX" in describe_relative("Alpha", "1M", worse)


def bars_for(closes, first=date(2026, 1, 1)):
    """Build bars with one close per day from ``first``."""
    rows = [PriceRow("X", first + timedelta(days=i), c, c, c, c, c, 1)
            for i, c in enumerate(closes)]
    return Bars.from_rows(rows)


def test_the_line_starts_at_100_and_rises_when_the_stock_outperforms():
    """The relative strength line is stock / AEX rebased to 100; it follows who does better."""
    series = rebase({
        "^AEX": bars_for([1000.0, 1010.0, 1020.0]),
        "UP.AS": bars_for([10.0, 11.0, 12.0]),       # +20% against the AEX's +2%
        "DOWN.AS": bars_for([10.0, 10.0, 9.0]),      # -10% against +2%
    })
    lines = relative_strength_lines(series)
    assert set(lines) == {"UP.AS", "DOWN.AS"}
    assert lines["UP.AS"][0] == pytest.approx(100.0)
    assert lines["UP.AS"][-1] == pytest.approx(120.0 / 102.0 * 100)
    assert np.all(np.diff(lines["UP.AS"]) > 0)       # rising: outperforming
    assert lines["DOWN.AS"][-1] < 100.0              # below 100: lagging


def test_without_the_aex_there_is_no_line():
    """The AEX is the yardstick; without it nothing is drawn."""
    assert relative_strength_lines(rebase({"A.AS": bars_for([1.0, 2.0])})) == {}


@pytest.fixture
def repo(tmp_path):
    """Provide a repository with the AEX and two stocks, one with a short history."""
    repository = PriceRepository.at_path(tmp_path / "r.db")
    repository.upsert_instruments([
        Instrument("^AEX", "AEX Index", "index"), Instrument("A.AS", "Alpha"),
        Instrument("NEW.AS", "Newbie"),
    ])
    first = END - timedelta(days=399)

    def store(symbol, closes, start):
        repository.upsert_prices([
            PriceRow(symbol, start + timedelta(days=i), c, c, c, c, c, 1)
            for i, c in enumerate(closes)
        ])

    store("^AEX", list(np.linspace(1000.0, 1200.0, 400)), first)
    store("A.AS", list(np.linspace(100.0, 300.0, 400)), first)     # triples; the AEX +20%
    store("NEW.AS", [50.0 + i for i in range(10)], END - timedelta(days=9))
    yield repository
    repository.close()


def test_watchlist_entries_carry_the_three_periods(repo):
    """A stock with a year of history has 1M, 3M and 1Y; the AEX itself has none."""
    entries = {e.symbol: e for e in build_watchlist(repo)}
    assert set(entries["A.AS"].relative) == {"1M", "3M", "1Y"}
    assert all(r.pct > 0 for r in entries["A.AS"].relative.values())
    assert entries["^AEX"].relative == {}
    assert entries["NEW.AS"].relative == {}


def test_the_aex_is_used_even_when_it_is_not_on_the_watchlist(repo):
    """Choosing only some stocks still compares them with the AEX."""
    entry = build_watchlist(repo, ["A.AS"])[0]
    assert set(entry.relative) == {"1M", "3M", "1Y"}


def test_the_table_shows_the_figures_and_says_what_they_mean(qapp, repo):
    """Cells show arrow and percentage; tooltips explain in words; empty ones show a dash."""
    model = WatchlistModel(build_watchlist(repo))
    names = [model.index(r, 0).data() for r in range(model.rowCount())]
    alpha, newbie, aex = (names.index(n) for n in ("Alpha", "Newbie", "AEX Index"))
    assert [model.index(alpha, c).data() for c in (8, 9, 10)] == [
        model.index(alpha, c).data() for c in (8, 9, 10)]
    assert all(model.index(alpha, c).data().startswith("▲ +") for c in (8, 9, 10))
    assert [model.index(newbie, c).data() for c in (8, 9, 10)] == ["-", "-", "-"]
    assert [model.index(aex, c).data() for c in (8, 9, 10)] == ["-", "-", "-"]
    tip = model.index(alpha, 10).data(Qt.ToolTipRole)
    assert tip.startswith("Alpha rose") and "better than the AEX" in tip
    assert model.index(newbie, 10).data(Qt.ToolTipRole) is None
    assert "last year" in model.headerData(10, Qt.Horizontal, Qt.ToolTipRole)


def test_the_column_sorts_by_the_figure_with_empty_cells_last(qapp, repo):
    """Sorting the 1Y column puts the stock with a figure first in both directions."""
    proxy = WatchlistSortProxy()
    proxy.setSourceModel(WatchlistModel(build_watchlist(repo)))
    proxy.setSortRole(SORT_ROLE)
    for order in (Qt.AscendingOrder, Qt.DescendingOrder):
        proxy.sort(10, order)
        assert proxy.index(0, 0).data() == "Alpha"


def compare_rows():
    """Series for a comparison: the AEX and two stocks, one beating it and one lagging."""
    def rows(symbol, closes):
        return [PriceRow(symbol, date(2026, 1, 1) + timedelta(days=i), c, c, c, c, c, 1)
                for i, c in enumerate(closes)]
    n = 120
    return [
        ("^AEX", "AEX", rows("^AEX", list(np.linspace(1000, 1050, n)))),
        ("UP.AS", "Up", rows("UP.AS", list(np.linspace(10, 14, n)))),
        ("DOWN.AS", "Down", rows("DOWN.AS", list(np.linspace(10, 9, n)))),
    ]


def test_the_panel_is_off_at_first_and_the_box_says_what_it_does(qapp):
    """The chart opens as before; the tick box has a plain-language tooltip."""
    window = CompareWindow(compare_rows())
    window.show()
    assert not window.rs_check.isChecked()
    assert not window.rs_plot.isVisible()
    assert "rises" in window.rs_check.toolTip() and "better" in window.rs_check.toolTip()
    assert window.rs_check.accessibleDescription() == window.rs_check.toolTip()


def test_ticking_the_box_shows_a_line_per_stock_and_not_for_the_aex(qapp):
    """Each stock gets a line starting at 100; the AEX, the yardstick, gets none."""
    window = CompareWindow(compare_rows())
    window.show()
    window.rs_check.setChecked(True)
    assert window.rs_plot.isVisible()
    assert set(window.relative) == {"UP.AS", "DOWN.AS"}
    assert window.relative["UP.AS"][0] == pytest.approx(100.0)
    assert window.relative["UP.AS"][-1] > 100.0 > window.relative["DOWN.AS"][-1]
    window.rs_check.setChecked(False)
    assert not window.rs_plot.isVisible()


def test_the_readout_adds_the_values_only_while_the_panel_is_shown(qapp):
    """The hover line lists each stock against the AEX when the panel is on."""
    window = CompareWindow(compare_rows())
    window.show()
    assert "vs AEX" not in window.readout.text()
    window.rs_check.setChecked(True)
    window.show_day(len(window.lines[0].dates) - 1)
    assert "| vs AEX:" in window.readout.text()


def test_the_panel_follows_the_range_buttons_and_the_time_axis(qapp):
    """Choosing a range redraws the lines from 100 again; the axis is linked to the chart."""
    window = CompareWindow(compare_rows())
    window.show()
    window.rs_check.setChecked(True)
    window.select_range("1M")
    assert window.relative["UP.AS"][0] == pytest.approx(100.0)
    assert len(window.relative["UP.AS"]) == len(window.lines[0].dates)
    window.plot.setXRange(window.lines[0].x[2], window.lines[0].x[10], padding=0)
    qapp.processEvents()
    assert window.rs_plot.viewRange()[0] == pytest.approx(window.plot.viewRange()[0])
