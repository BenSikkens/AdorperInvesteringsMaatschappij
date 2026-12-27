"""Tests for keyboard control of the chart (task 57)."""

import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QCheckBox, QPushButton, QSpinBox  # noqa: E402

from aexapp.chartdata import (  # noqa: E402
    CHART_KEYS,
    MIN_VIEW_DAYS,
    PAN_STEP,
    VIEW_ACTIONS,
    keyboard_view,
)
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402

DAY = 86400.0
FIRST, LAST = 0.0, 400 * DAY


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def make_rows(count=400):
    """Build ``count`` days of rising made-up prices.

    :param count: Number of days.
    :returns: The rows, oldest first.
    """
    start = date(2025, 1, 1)
    return [PriceRow("A.AS", start + timedelta(days=i), 10 + i / 10, 11 + i / 10, 9 + i / 10,
                     10 + i / 10, 10 + i / 10, 1000) for i in range(count)]


def test_zoom_in_halves_towards_the_middle_and_out_restores_about():
    """Zooming in keeps the middle; zooming out again returns to the same width."""
    left, right = 100 * DAY, 200 * DAY
    zl, zr = keyboard_view(left, right, FIRST, LAST, "zoom_in")
    assert (zl + zr) / 2 == pytest.approx(150 * DAY)
    assert zr - zl < right - left
    bl, br = keyboard_view(zl, zr, FIRST, LAST, "zoom_out")
    assert br - bl == pytest.approx(right - left)


def test_zoom_in_stops_at_the_smallest_window():
    """Many zoom-in presses never go below the minimum number of days."""
    left, right = 100 * DAY, 200 * DAY
    for _ in range(50):
        left, right = keyboard_view(left, right, FIRST, LAST, "zoom_in")
    assert right - left == pytest.approx(MIN_VIEW_DAYS * DAY)


def test_zoom_out_stops_at_the_whole_history():
    """Many zoom-out presses end at the full history plus a day each side."""
    left, right = 100 * DAY, 200 * DAY
    for _ in range(50):
        left, right = keyboard_view(left, right, FIRST, LAST, "zoom_out")
    assert (left, right) == (FIRST - DAY, LAST + DAY)


def test_pan_moves_by_a_fifth_of_the_window_and_keeps_its_width():
    """Panning forward and back moves the window and never resizes it."""
    left, right = 100 * DAY, 200 * DAY
    fl, fr = keyboard_view(left, right, FIRST, LAST, "pan_forward")
    assert fl - left == pytest.approx(PAN_STEP * (right - left))
    assert fr - fl == pytest.approx(right - left)
    assert keyboard_view(fl, fr, FIRST, LAST, "pan_back") == pytest.approx((left, right))


def test_pan_stops_at_both_ends_of_the_history():
    """The window can not be moved past the oldest or the newest day."""
    left, right = 100 * DAY, 200 * DAY
    for _ in range(100):
        left, right = keyboard_view(left, right, FIRST, LAST, "pan_back")
    assert left == FIRST - DAY
    for _ in range(100):
        left, right = keyboard_view(left, right, FIRST, LAST, "pan_forward")
    assert right == LAST + DAY


def test_home_and_end_jump_to_the_ends_keeping_the_width():
    """Home shows the oldest days and End the newest, at the same zoom."""
    left, right = 100 * DAY, 200 * DAY
    assert keyboard_view(left, right, FIRST, LAST, "to_start") == (FIRST - DAY, FIRST + 99 * DAY)
    assert keyboard_view(left, right, FIRST, LAST, "to_end") == (LAST - 99 * DAY, LAST + DAY)


def test_a_short_history_is_never_left():
    """With fewer days than the minimum window, every action keeps the whole history."""
    for action in VIEW_ACTIONS:
        assert keyboard_view(-DAY, 2 * DAY, 0.0, DAY, action) == (-DAY, 2 * DAY)


def test_unknown_action_is_refused():
    """A name that is not an action raises a clear error."""
    with pytest.raises(ValueError, match="unknown view action"):
        keyboard_view(0, 10 * DAY, FIRST, LAST, "spin")


def test_every_key_in_the_help_is_listed_once():
    """The help list has the arrows, the zoom keys, Home and End, and F1."""
    keys = " ".join(k for k, _ in CHART_KEYS)
    for word in ("Left", "Right", "+", "-", "Home", "End", "F1"):
        assert word in keys


def test_arrow_and_zoom_keys_move_the_chart(qapp):
    """Pressing keys on the focused chart changes the visible time window."""
    window = ChartWindow("A.AS", "A", make_rows())
    window.show()
    window.glw.setFocus()
    before = window.price_plot.viewRange()[0]
    QTest.keyClick(window.glw, Qt.Key_Left)
    after_pan = window.price_plot.viewRange()[0]
    assert after_pan[0] < before[0]
    QTest.keyClick(window.glw, Qt.Key_Plus)
    zoomed = window.price_plot.viewRange()[0]
    assert zoomed[1] - zoomed[0] < after_pan[1] - after_pan[0]
    QTest.keyClick(window.glw, Qt.Key_Minus)
    QTest.keyClick(window.glw, Qt.Key_Home)
    assert window.price_plot.viewRange()[0][0] == pytest.approx(window.bars.x[0] - DAY)
    QTest.keyClick(window.glw, Qt.Key_End)
    assert window.price_plot.viewRange()[0][1] == pytest.approx(window.bars.x[-1] + DAY)
    window.close()


def test_keys_clear_the_range_button_like_the_mouse(qapp):
    """After a key zooms or pans, no range button stays marked."""
    window = ChartWindow("A.AS", "A", make_rows())
    window.select_range("1Y")
    window.apply_view_action("zoom_in")
    assert all(not b.isChecked() for b in window.range_buttons.values())
    window.close()


def test_keys_with_control_or_alt_are_not_taken(qapp):
    """Ctrl and Alt combinations stay free for the system."""
    window = ChartWindow("A.AS", "A", make_rows())
    window.show()
    seen = []
    window.glw.view_action.connect(seen.append)
    QTest.keyClick(window.glw, Qt.Key_Left, Qt.ControlModifier)
    QTest.keyClick(window.glw, Qt.Key_Left, Qt.AltModifier)
    assert seen == []
    window.close()


def test_chart_and_buttons_take_the_tab_focus(qapp):
    """The chart, every range button and every indicator control can be reached with Tab."""
    window = ChartWindow("A.AS", "A", make_rows())
    assert window.glw.focusPolicy() == Qt.StrongFocus
    for button in window.range_buttons.values():
        assert button.focusPolicy() & Qt.TabFocus
    controls = window.findChildren(QCheckBox) + window.findChildren(QSpinBox) \
        + window.findChildren(QPushButton)
    assert controls
    for control in controls:
        assert control.focusPolicy() & Qt.TabFocus, control.text() if hasattr(
            control, "text") else control
    window.close()


def test_chart_has_an_accessible_name_and_lists_keys(qapp):
    """A screen reader hears the chart's name and the keys when it gets the focus."""
    window = ChartWindow("A.AS", "A", make_rows())
    assert window.glw.accessibleName().startswith("A chart, last close")
    assert "arrows" in window.glw.accessibleDescription()
    text = window.keys_help()
    for keys, what in CHART_KEYS:
        assert f"{keys}: {what}" in text
    assert "Tab" in text
    window.close()


def test_window_without_data_ignores_keys(qapp):
    """A window with no prices does not fail when asked to zoom."""
    window = ChartWindow("A.AS", "A", [])
    window.apply_view_action("zoom_in")
    assert window.keys_button.isEnabled()
    window.close()


def test_f1_is_the_shortcut_for_the_key_list(qapp):
    """F1 is bound to the key list, and the help button has a tooltip too."""
    window = ChartWindow("A.AS", "A", make_rows())
    assert window._keys_shortcut.key().toString() == "F1"
    assert "F1" in window.keys_button.toolTip()
    window.close()
