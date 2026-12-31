"""Tests for the grouped list of indicators beside a chart (offscreen Qt)."""

import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QAbstractSpinBox,
    QApplication,
    QCheckBox,
    QLabel,
    QPushButton,
    QToolButton,
)

from aexapp.chartdata import PANEL_SWITCHES, PRICE_SWITCHES, IndicatorSettings  # noqa: E402
from aexapp.custom_indicators import CustomIndicator  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402
from aexapp.ui.custom_store import CustomStore, SharedCustom  # noqa: E402
from aexapp.ui.indicator_panel import (  # noqa: E402
    CUSTOM_HEADING,
    PANEL_HEADING,
    PRICE_HEADING,
    PanelScroll,
)

LONG = "A very long name of my own & more"


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def make_rows():
    """Build 120 days of prices with a drifting close."""
    start = date(2025, 1, 1)
    return [
        PriceRow("A.AS", start + timedelta(days=i), 10 + i * 0.1, 11 + i * 0.1, 9 + i * 0.1,
                 10.5 + i * 0.1, 10.5 + i * 0.1, 1000)
        for i in range(120)
    ]


def chart(*indicators, docked=True):
    """Open a chart with some indicators of your own.

    :param indicators: The indicators.
    :param docked: Whether the host places the list.
    :returns: The window.
    """
    shared = SharedCustom(CustomStore(lambda: list(indicators), lambda chosen: True))
    return ChartWindow("A.AS", "Alpha", make_rows(), docked_controls=docked, custom=shared)


def rows_of(panel, heading):
    """Return the rows under a heading.

    :param panel: The list.
    :param heading: Which group.
    :returns: The widgets, without the heading.
    """
    column = panel.groups[heading][1]
    return [column.itemAt(i).widget() for i in range(1, column.count())]


def test_three_headed_groups_hold_every_indicator(qapp):
    """Price lines, then panels with the volume average first, then your own."""
    window = chart(CustomIndicator("Mine", "line(close)\n"))
    panel = window.controls_panel
    for heading, (group, column) in panel.groups.items():
        assert column.itemAt(0).widget().text() == heading
        assert not group.isHidden()
    assert list(panel.groups) == [PRICE_HEADING, PANEL_HEADING, CUSTOM_HEADING]
    assert len(rows_of(panel, PRICE_HEADING)) == len(PRICE_SWITCHES)
    assert len(rows_of(panel, PANEL_HEADING)) == len(PANEL_SWITCHES) + 1
    volume = rows_of(panel, PANEL_HEADING)[0]
    assert volume.findChild(QCheckBox) is None
    assert volume.findChild(QLabel).text() == "Volume average 20"
    window.close()


def test_a_row_is_a_name_and_at_most_one_settings_button(qapp):
    """No number fields and no wide buttons stand in the list."""
    window = chart()
    panel = window.controls_panel
    for heading in (PRICE_HEADING, PANEL_HEADING):
        for row in rows_of(panel, heading):
            assert len(row.findChildren(QToolButton)) <= 1
            assert not row.findChildren(QPushButton)
    assert not panel.findChildren(QAbstractSpinBox)
    buttons = [window.guide_button, window.keys_button, window.custom_button]
    assert all(panel.isAncestorOf(button) for button in buttons)
    window.close()


@pytest.mark.parametrize(("key", "field"), [
    ("sar", "sar_step"), ("divergence", "div_lookback"), ("rsi", "rsi_period"),
    ("atr", "atr_period"), ("adx", "adx_period"), ("volume", "volume_period"),
])
def test_the_settings_button_holds_the_number(qapp, monkeypatch, key, field):
    """Each plain number is in the window its button opens."""
    window = chart()
    opened = []
    dialog = window.number_dialogs[key]
    monkeypatch.setattr(dialog, "exec", lambda: opened.append(key))
    button = {"sar": window.sar_button, "divergence": window.div_button,
              "rsi": window.rsi_button, "atr": window.atr_button,
              "adx": window.adx_button, "volume": window.volume_button}[key]
    button.click()
    assert opened == [key] and dialog.isAncestorOf(getattr(window, field))
    window.close()


def test_the_names_show_the_periods(qapp):
    """A changed number is seen in the list."""
    window = chart()
    window.rsi_period.setValue(9)
    window.volume_period.setValue(30)
    assert window.rsi_check.text() == "RSI 9"
    assert window.volume_label.text() == "Volume average 30"
    window.close()


def test_a_heading_without_rows_of_its_own_is_left_out(qapp):
    """No own indicators, no third heading."""
    window = chart()
    assert window.controls_panel.groups[CUSTOM_HEADING][0].isHidden()
    window.close()


@pytest.mark.parametrize("scale", [1.0, 1.5])
def test_no_name_is_cut_off_and_nothing_scrolls_sideways(qapp, scale):
    """The list is as wide as its longest name, also in a larger font."""
    normal = qapp.font()
    bigger = qapp.font()
    bigger.setPointSizeF(normal.pointSizeF() * scale)
    qapp.setFont(bigger)
    try:
        window = chart(CustomIndicator(LONG, "line(close)\n"), docked=False)
        window.resize(1000, 640)
        window.show()
        qapp.processEvents()
        area = window.controls_area
        assert isinstance(area, PanelScroll)
        assert area.viewport().width() >= window.controls_panel.minimumSizeHint().width()
        assert not area.horizontalScrollBar().isVisible()
        for box in window.controls_panel.findChildren(QCheckBox):
            assert box.width() >= box.sizeHint().width()
        assert window.custom_boxes[LONG].accessibleName() == LONG
        assert "\n" in window.custom_boxes[LONG].text()
        window.close()
    finally:
        qapp.setFont(normal)


def test_every_control_has_a_name_a_tip_and_takes_the_keyboard(qapp):
    """Tick boxes and settings buttons can be reached, read and explained."""
    window = chart()
    for widget in window.control_chain():
        if isinstance(widget, (QCheckBox, QToolButton)):
            assert widget.focusPolicy() & Qt.TabFocus
            assert widget.toolTip(), widget.accessibleName()
            assert widget.accessibleName() or widget.text()
    window.close()


def test_an_old_settings_file_with_the_fold_is_still_read():
    """The key of the former "Advanced" button is ignored."""
    assert IndicatorSettings.from_dict({"advanced_open": True}) == IndicatorSettings()
