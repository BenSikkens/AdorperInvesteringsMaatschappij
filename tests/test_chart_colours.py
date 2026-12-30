"""Tests for the chart colours: house background, readable lines, more than colour alone."""

import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp import colours, rendering  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402
from aexapp.ui.compare_window import STYLES, CompareWindow, line_style  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    """Provide the one Qt application."""
    return QApplication.instance() or QApplication([])


def rows(symbol: str, step: int = 1) -> list[PriceRow]:
    """Make 120 days of prices that go up and down.

    :param symbol: Ticker of the rows.
    :param step: Makes the series of different stocks differ.
    :returns: The rows.
    """
    return [PriceRow(symbol, date(2026, 1, 1) + timedelta(days=i), 100 + i % 5, 104 + i % 7,
                     96 + i % 3, 101 + i * step % 6, 100, 1000 + 40 * (i % 9))
            for i in range(120)]


@pytest.mark.parametrize("colour", colours.CHART_MARKS)
def test_every_line_stands_out_from_the_chart_background(colour):
    """At least 3 to 1, the accessibility rule for graphics."""
    assert colours.contrast(colour, colours.CHART_BACKGROUND) >= 3


def test_spike_bars_differ_in_lightness_from_ordinary_ones():
    """A spike is seen without seeing its colour."""
    assert colours.contrast(colours.SPIKE_COLOUR, colours.VOLUME_COLOUR) >= 2


def test_compared_stocks_differ_in_style_as_well_as_colour():
    """Many stocks never share both, and none looks like the dashed index."""
    pairs = [line_style(n) for n in range(28)]
    assert len(set(pairs)) == 28 and Qt.DashLine not in STYLES
    assert all(line_style(n)[1] != line_style(n + 1)[1] for n in range(28))


@pytest.mark.parametrize("software", [False, True])
def test_the_charts_have_the_house_background(qapp, software):
    """Also with software rendering."""
    rendering.apply_rendering(software)
    try:
        chart = ChartWindow("A", "Test", rows("A"))
        compare = CompareWindow([("^AEX", "AEX", rows("^AEX")), ("A", "A", rows("A", 5))])
        for window, view in ((chart, chart.glw), (compare, compare.glw)):
            window.resize(1000, 600)
            window.show()
            QApplication.processEvents()
            picture = view.grab().toImage()
            corner = picture.pixelColor(picture.width() - 3, picture.height() - 3)
            assert corner == QColor(colours.CHART_BACKGROUND)
            window.close()
    finally:
        rendering.apply_rendering(False)


def test_the_rsi_line_is_named_with_its_latest_value(qapp):
    """Every panel line is in a legend."""
    chart = ChartWindow("A", "Test", rows("A"))
    chart.set_rsi(type(chart.rsi)(True, 14))
    labels = [label.text for _, label in chart.rsi_legend.items]
    assert len(labels) == 1 and labels[0].startswith("RSI 14: ")


def test_the_comparison_names_every_line_in_its_legend(qapp):
    """The index is dashed; each stock has its own style, also in the relative strength."""
    window = CompareWindow([("^AEX", "AEX", rows("^AEX")), ("A", "A", rows("A", 5)),
                            ("B", "B", rows("B", 7))])
    assert [label.text for _, label in window.legend.items] == ["^AEX", "A", "B"]
    styles = [sample.item.opts["pen"].style() for sample, _ in window.legend.items]
    assert styles == [Qt.DashLine, Qt.SolidLine, Qt.DashDotLine]
    relative = [item.opts["pen"].style() for item in window.rs_plot.listDataItems()]
    assert relative == [Qt.SolidLine, Qt.DashDotLine]
