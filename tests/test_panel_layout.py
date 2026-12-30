"""Tests for how a chart divides its height, and for scrolling the panels."""

import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QWheelEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.panel_layout import MIN_HEIGHT, PRICE_SHARE, divide, least_total  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_panels import ChartPanelsWindow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402

CHECKS = ("rsi_check", "macd_check", "atr_check", "adx_check", "stoch_check", "obv_check")


@pytest.fixture(scope="module")
def qapp():
    """Return the one Qt application of the test run.

    :returns: The application.
    """
    return QApplication.instance() or QApplication([])


def rows():
    """Make 200 days of made-up prices.

    :returns: The rows.
    """
    return [PriceRow("A.AS", date(2026, 1, 1) + timedelta(days=i), 10 + i % 9, 12 + i % 9,
                     9 + i % 9, 11 + i % 9, 11 + i % 9, 1000 + i) for i in range(200)]


def panels(chart):
    """List the six panels below the volume.

    :returns: The plots, top to bottom.
    """
    return [chart.rsi_plot, chart.macd_plot, chart.atr_plot, chart.adx_plot,
            chart.stoch_plot, chart.obv_plot]


def shown(chart):
    """Return the positions of the panels on screen.

    :returns: Indexes into :func:`panels`.
    """
    return [i for i, plot in enumerate(panels(chart)) if plot.isVisible()]


def open_chart(width=1000, height=640, on=CHECKS, docked=False):
    """Show a chart with panels switched on, as the user would see it.

    :returns: ``(window, chart)``.
    """
    chart = ChartWindow("A.AS", "Alpha", rows(), docked_controls=docked)
    window = ChartPanelsWindow(chart) if docked else chart
    window.resize(width, height)
    window.show()
    window.activateWindow()
    QApplication.processEvents()
    for name in on:
        getattr(chart, name).setChecked(True)
    QApplication.processEvents()
    return window, chart


def test_divide_keeps_the_price_and_the_minimums_and_scrolls_the_rest():
    """Six panels in a small height: two fit, the price keeps its share, four can be scrolled."""
    found = divide(500, 80, [100] * 6)
    assert found.price >= 500 * PRICE_SHARE
    assert found.volume >= 80 and found.panels == tuple(found.panels) and len(found.panels) == 2
    assert min(found.panels) >= 100 and found.last_first == 4
    assert found.price + found.volume + sum(found.panels) == 500
    assert divide(500, 80, [100] * 6, first=99).first == 4
    dated = divide(700, 80, [100] * 6, dates=30)
    assert dated.price + dated.volume + sum(dated.panels) == 670 and dated.price >= 280


def test_divide_shares_the_height_when_all_fit():
    """A tall chart shows everything, the price chart largest and no scrolling."""
    found = divide(1200, 80, [80, 80])
    assert found.last_first == 0 and len(found.panels) == 2
    assert found.price > found.panels[0] > found.volume >= MIN_HEIGHT


def test_divide_shows_one_panel_however_small_the_chart_is():
    """There is always something to scroll to."""
    assert len(divide(100, 80, [80, 80, 80]).panels) == 1
    assert divide(600, 80, []).panels == ()


def test_least_total_is_where_price_volume_and_one_panel_fit():
    """At that height nothing is below its minimum; one pixel less and something is."""
    for tallest in (80, 127, 143):
        total = least_total(90, [80, tallest], dates=40)
        found = divide(total, 90, [tallest], dates=40)
        assert found.price >= total * PRICE_SHARE
        assert found.volume >= 90 and found.panels[0] >= tallest
        less = divide(total - 1, 90, [tallest], dates=40)
        assert less.price < (total - 1) * PRICE_SHARE
    assert least_total(80, []) >= 80


@pytest.mark.parametrize("docked", [False, True])
@pytest.mark.parametrize("points", [1.0, 1.5])
def test_all_panels_on_stay_readable(qapp, docked, points):
    """The price keeps 40%, every chart shown has room for its title and legend."""
    normal = qapp.font()
    bigger = qapp.font()
    bigger.setPointSizeF(normal.pointSizeF() * points)
    qapp.setFont(bigger)
    try:
        window, chart = open_chart(*((1250, 780) if docked else (1000, 640)), docked=docked)
        total = chart._chart_height()
        assert chart.price_plot.size().height() >= PRICE_SHARE * total - 1
        assert shown(chart) and chart.panel_scroll.isVisible()
        for first in range(chart.panel_scroll.maximum() + 1):
            chart.panel_scroll.setValue(first)
            QApplication.processEvents()
            for plot in [chart.volume_plot, *(panels(chart)[i] for i in shown(chart))]:
                height = plot.size().height()
                assert height >= MIN_HEIGHT - 1
                assert plot.getAxis("left").label.boundingRect().width() <= height
                if plot.legend is not None:
                    assert plot.legend.boundingRect().height() <= height
        window.close()
    finally:
        qapp.setFont(normal)


def test_every_panel_can_be_reached_and_only_the_lowest_has_dates(qapp):
    """Scrolling from top to bottom shows all six, with the price chart staying."""
    window, chart = open_chart()
    seen = set()
    for first in range(chart.panel_scroll.maximum() + 1):
        chart.panel_scroll.setValue(first)
        QApplication.processEvents()
        seen.update(shown(chart))
        assert chart.price_plot.isVisible() and chart.volume_plot.isVisible()
        dated = [p for p in (chart.volume_plot, *panels(chart))
                 if p.isVisible() and p.getAxis("bottom").isVisible()]
        assert dated == [panels(chart)[shown(chart)[-1]]]
    assert seen == set(range(6))
    window.close()


def test_arrows_scroll_and_all_charts_keep_the_same_days(qapp):
    """Up and down on the chart or the bar scroll; the days shown do not change."""
    window, chart = open_chart()
    chart.panel_scroll.setValue(0)
    chart.show_range(chart.bars.x[40], chart.bars.x[120])
    days = chart.price_plot.viewRange()[0]
    chart.glw.setFocus()
    QTest.keyClick(chart.glw, Qt.Key_Down)
    QApplication.processEvents()
    assert chart.panel_scroll.value() == 1 and shown(chart)[0] == 1
    QTest.keyClick(chart.panel_scroll, Qt.Key_Down)
    QTest.keyClick(chart.glw, Qt.Key_Up)
    QApplication.processEvents()
    assert chart.panel_scroll.value() == 1
    assert chart.price_plot.viewRange()[0] == pytest.approx(days)
    day = 86400
    for i in shown(chart):
        assert panels(chart)[i].viewRange()[0] == pytest.approx(days, abs=3 * day)
    window.close()


def test_the_wheel_over_the_chart_still_zooms(qapp):
    """Turning the wheel on a chart changes the days, not the scroll position."""
    window, chart = open_chart()
    chart.panel_scroll.setValue(0)
    QApplication.processEvents()
    left, right = chart.price_plot.viewRange()[0]
    spot = chart.glw.mapFromScene(chart.price_plot.sceneBoundingRect().center())
    wheel = QWheelEvent(QPointF(spot), chart.glw.viewport().mapToGlobal(QPointF(spot)),
                        QPoint(), QPoint(0, 120), Qt.NoButton, Qt.NoModifier,
                        Qt.NoScrollPhase, False)
    QApplication.sendEvent(chart.glw.viewport(), wheel)
    QApplication.processEvents()
    after = chart.price_plot.viewRange()[0]
    assert after[1] - after[0] < right - left
    assert chart.panel_scroll.value() == 0
    window.close()


def test_no_scroll_bar_when_everything_fits(qapp):
    """One panel fits; six fit after the window is made much taller."""
    window, chart = open_chart(on=("rsi_check",))
    assert not chart.panel_scroll.isVisible() and shown(chart) == [0]
    window.close()
    window, chart = open_chart()
    assert chart.panel_scroll.isVisible()
    window.resize(1000, 1600)
    QApplication.processEvents()
    assert not chart.panel_scroll.isVisible() and shown(chart) == list(range(6))
    window.close()


def test_a_panel_switched_on_is_brought_into_view(qapp):
    """Ticking a panel below the visible ones scrolls to it."""
    window, chart = open_chart(on=CHECKS[:5])
    chart.panel_scroll.setValue(0)
    chart.obv_check.setChecked(True)
    QApplication.processEvents()
    assert chart.obv_plot.isVisible()
    window.close()


@pytest.mark.parametrize("docked", [False, True])
def test_a_window_cannot_get_too_low_for_the_price_chart(qapp, docked):
    """Making the window very low with a large font stops where the price keeps its share."""
    normal = qapp.font()
    bigger = qapp.font()
    bigger.setPointSizeF(normal.pointSizeF() * 1.8)
    qapp.setFont(bigger)
    try:
        window, chart = open_chart(1000, 200, docked=docked)
        for first in range(chart.panel_scroll.maximum() + 1):
            chart.panel_scroll.setValue(first)
            QApplication.processEvents()
            assert chart.price_plot.size().height() >= PRICE_SHARE * chart._chart_height() - 1
            for i in shown(chart):
                assert panels(chart)[i].size().height() >= MIN_HEIGHT - 1
        window.close()
    finally:
        qapp.setFont(normal)
