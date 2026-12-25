"""Tests for linking the time axes of chart windows (offscreen Qt)."""

import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.axis_link import AxisLinker  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402
from aexapp.ui.compare_window import CompareWindow  # noqa: E402
from aexapp.ui.main_window import MainWindow  # noqa: E402
from aexapp.watchlist import WatchlistEntry  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def rows(symbol="A.AS", n=400):
    """Build ``n`` consecutive daily rows."""
    start = date(2025, 1, 1)
    return [
        PriceRow(symbol, start + timedelta(days=i), 10 + i, 12 + i, 9 + i, 11 + i, 11 + i, 100)
        for i in range(n)
    ]


def xrange(window):
    """Return the visible time range of a chart window's time plot."""
    return tuple(window.time_plot.viewRange()[0])


def make_pair(linker):
    """Two chart windows registered with ``linker``."""
    one, two = ChartWindow("A.AS", "Alpha", rows()), ChartWindow("B.AS", "Beta", rows("B.AS"))
    linker.add(one.time_plot)
    linker.add(two.time_plot)
    return one, two


def same(a, b):
    """Whether two ranges are equal within rounding."""
    return a == pytest.approx(b)


def test_zooming_one_chart_zooms_the_other(qapp):
    """With linking on, a range set on one window is set on the other."""
    one, two = make_pair(AxisLinker(enabled=True))
    start = one.bars.x[100]
    one.show_range(start, start + 30 * 86400)
    assert same(xrange(two), xrange(one))
    assert same(xrange(two)[0], start)


def test_linking_off_leaves_the_other_chart_alone(qapp):
    """With linking off the charts move independently."""
    linker = AxisLinker(enabled=False)
    one, two = make_pair(linker)
    before = xrange(two)
    one.show_range(one.bars.x[100], one.bars.x[130])
    assert xrange(two) == before and not same(xrange(one), before)


def test_switching_on_lines_up_with_the_last_change(qapp):
    """Turning linking on again adopts the range that was set last."""
    linker = AxisLinker(enabled=False)
    one, two = make_pair(linker)
    one.show_range(one.bars.x[50], one.bars.x[80])
    two.show_range(two.bars.x[200], two.bars.x[260])  # the last change
    linker.set_enabled(True)
    assert same(xrange(one), xrange(two))
    assert same(xrange(one)[0], two.bars.x[200])


def test_a_new_chart_takes_over_the_linked_range(qapp):
    """A chart opened while linked shows the same period as the others."""
    linker = AxisLinker(enabled=True)
    one, _two = make_pair(linker)
    one.show_range(one.bars.x[100], one.bars.x[140])
    third = ChartWindow("C.AS", "Gamma", rows("C.AS"))
    linker.add(third.time_plot)
    assert same(xrange(third), xrange(one))


def test_comparison_and_candlestick_windows_link_together(qapp):
    """The comparison chart takes part like any other chart."""
    linker = AxisLinker(enabled=True)
    chart = ChartWindow("A.AS", "Alpha", rows())
    compare = CompareWindow([("^AEX", "AEX", rows("^AEX")), ("A.AS", "Alpha", rows())])
    linker.add(chart.time_plot)
    linker.add(compare.time_plot)
    chart.show_range(chart.bars.x[100], chart.bars.x[160])
    assert same(xrange(compare), xrange(chart))


def test_removed_charts_are_not_touched_and_dead_ones_are_dropped(qapp):
    """A closed window must not break zooming in the others."""
    linker = AxisLinker(enabled=True)
    one, two = make_pair(linker)
    linker.remove(two.time_plot)
    before = xrange(two)
    one.show_range(one.bars.x[10], one.bars.x[40])
    assert xrange(two) == before

    class Dead:
        sigXRangeChanged = one.time_plot.sigXRangeChanged

        def setXRange(self, *args, **kwargs):  # noqa: N802 - pyqtgraph's name
            raise RuntimeError("wrapped C/C++ object has been deleted")

    linker.add(Dead())
    one.show_range(one.bars.x[20], one.bars.x[50])  # must not raise
    assert len(linker._plots) == 1


def test_chart_without_data_has_nothing_to_link(qapp):
    """A window with no stored prices has no time plot."""
    assert ChartWindow("X.AS", "Empty", []).time_plot is None


def test_main_window_links_open_charts_and_has_a_switch(qapp):
    """Charts opened from the table are linked, and the checkbox switches it."""
    entries = [WatchlistEntry("A.AS", "Alpha", 5.0, 3.0, date(2026, 12, 21)),
               WatchlistEntry("B.AS", "Beta", 5.0, 3.0, date(2026, 12, 21))]
    window = MainWindow(lambda: entries, load_prices=lambda s: rows(s))
    window.reload()
    window.show()
    assert window.link_box.isChecked() and window.linker.enabled
    window.table.doubleClicked.emit(window.proxy.index(0, 0))
    window.table.doubleClicked.emit(window.proxy.index(1, 0))
    one, two = window.charts
    one.show_range(one.bars.x[100], one.bars.x[130])
    assert same(xrange(two), xrange(one))

    window.link_box.setChecked(False)
    assert not window.linker.enabled
    before = xrange(two)
    one.show_range(one.bars.x[200], one.bars.x[230])
    assert xrange(two) == before

    one.close()
    two.close()
    QApplication.processEvents()
    QApplication.sendPostedEvents(None, 0)
    assert window.charts == [] and window.linker._plots == {}
