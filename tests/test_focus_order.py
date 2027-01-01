"""Tests for the tab order, the visible focus and the focus on open and close (task 60)."""

import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402
from aexapp.ui.compare_window import CompareWindow  # noqa: E402
from aexapp.ui.focus_order import (  # noqa: E402
    FOCUS_COLOUR,
    focus_frame_style,
    restore_focus,
    set_tab_order,
    tab_stops,
)
from aexapp.ui.main_window import MainWindow  # noqa: E402
from aexapp.watchlist import WatchlistEntry  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def make_rows(count=120):
    """Build ``count`` days of rising made-up prices.

    :param count: Number of days.
    :returns: The rows, oldest first.
    """
    start = date(2026, 1, 1)
    return [PriceRow("A.AS", start + timedelta(days=i), 10 + i / 10, 11 + i / 10, 9 + i / 10,
                     10 + i / 10, 10 + i / 10, 1000) for i in range(count)]


def make_main(**kwargs):
    """Build a main window with two stocks and a price loader.

    :param kwargs: Extra arguments for :class:`MainWindow`.
    :returns: The window, already loaded and shown.
    """
    entries = [WatchlistEntry("A.AS", "Alpha", 5.0, 3.0, date(2026, 12, 21)),
               WatchlistEntry("B.AS", "Beta", 7.0, 1.0, date(2026, 12, 21))]
    window = MainWindow(lambda: entries, load_prices=lambda s: make_rows(), **kwargs)
    window.reload()
    window.show()
    return window


def test_main_window_tab_order_is_table_then_buttons(qapp):
    """Tab goes table, Compare, then the other buttons; the settings are a window apart."""
    window = make_main()
    window.compare_button.setEnabled(True)
    stops = tab_stops(window.table)
    assert stops[0] is window.table
    assert stops.index(window.compare_button) == 1
    assert window.link_box not in stops and window.rendering_box not in stops
    buttons = [window.compare_button, window.update_button, window.edit_button,
               window.export_button]
    shown = [w for w in buttons if w in stops]
    assert [stops.index(w) for w in shown] == sorted(stops.index(w) for w in shown)
    window.close()


def test_chart_tab_order_is_chart_then_controls_then_range_buttons(qapp):
    """In a chart window Tab visits the chart, the indicator list, then 1M ... Max."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.show()
    stops = tab_stops(window.glw)
    assert stops[0] is window.glw
    ranges = list(window.range_buttons.values())
    assert stops[-len(ranges):] == ranges
    middle = stops[1:-len(ranges)]
    listed = [w for w in window.control_chain() if w in middle]
    assert [w for w in middle if w in listed] == listed
    assert window.sma_check in middle and window.rsi_button in middle
    assert middle.index(window.sma_check) < middle.index(window.rsi_check) \
        < middle.index(window.keys_button)
    window.close()


def test_controls_out_of_use_are_not_tab_stops(qapp):
    """The row of an indicator that is not in use is skipped."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.show()
    window.set_unused(frozenset({"rsi"}))
    stops = tab_stops(window.glw)
    assert window.rsi_check not in stops and window.rsi_button not in stops
    assert window.macd_check in stops
    window.close()


def test_chart_without_data_still_has_a_tab_order(qapp):
    """A window with no prices starts on a range button and does not fail."""
    window = ChartWindow("A.AS", "Alpha", [])
    window.show()
    assert window.focus_target is window.range_buttons["1M"]
    stops = tab_stops(window.range_buttons["1M"])
    assert window.range_buttons["Max"] in stops
    window.close()


def test_compare_window_tab_order_and_no_hidden_stop(qapp):
    """The comparison goes tick box, then range buttons; its chart is not a hidden stop."""
    window = CompareWindow([("^AEX", "AEX", make_rows()), ("A.AS", "Alpha", make_rows())])
    window.show()
    stops = tab_stops(window.rs_check)
    assert stops == [window.rs_check, *window.range_buttons.values()]
    assert window.focus_target is window.rs_check
    window.close()


def test_set_tab_order_skips_none(qapp):
    """``None`` entries are ignored."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    set_tab_order([None, window.sma_check, None, window.ema_check])
    window.close()


def test_focus_style_keeps_the_size_and_names_the_selector():
    """The frame is transparent until the focus arrives, so nothing moves."""
    style = focus_frame_style("QTableView")
    assert "QTableView {border: 2px solid transparent;}" in style
    assert f"QTableView:focus {{border: 2px solid {FOCUS_COLOUR};}}" in style


def grab_bytes(widget):
    """Render a widget to bytes.

    :param widget: Any shown widget.
    :returns: The raw pixels.
    """
    image = widget.grab().toImage()
    return bytes(image.constBits())


def tab_through(window, first):
    """Press Tab through a window and list the controls whose look did not change.

    Real key presses are used, because some styles draw a focus mark only after the
    focus moved by keyboard.

    :param window: A shown window.
    :param first: The widget to start from; it gets the focus with a mouse click first.
    :returns: Names of the controls that looked the same with and without the focus.
    """
    assert QTest.qWaitForWindowActive(window)
    stops = tab_stops(first)
    first.setFocus(Qt.MouseFocusReason)
    qapp = QApplication.instance()
    qapp.processEvents()
    unchanged = []
    for control in stops[1:]:
        before = grab_bytes(control)
        QTest.keyClick(QApplication.focusWidget(), Qt.Key_Tab)
        qapp.processEvents()
        current = window.focusWidget()
        assert current is control or control.isAncestorOf(current), control
        if grab_bytes(control) == before:
            unchanged.append(control.objectName() or type(control).__name__)
    return unchanged


def test_focus_can_be_seen_on_every_chart_control(qapp):
    """Tabbing to any control of a chart window changes how it is drawn."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.resize(1100, 700)
    window.show()
    assert tab_through(window, window.glw) == []
    window.close()


def test_focus_can_be_seen_on_every_main_window_control(qapp):
    """Tabbing through the main window changes how each control is drawn."""
    window = make_main()
    window.compare_button.setEnabled(True)
    assert tab_through(window, window.table) == []
    window.close()


def test_focus_can_be_seen_in_the_comparison_window(qapp):
    """The tick box and the range buttons of a comparison show the focus."""
    window = CompareWindow([("^AEX", "AEX", make_rows()), ("A.AS", "Alpha", make_rows())])
    window.show()
    assert tab_through(window, window.rs_check) == []
    window.close()


def test_opening_a_chart_puts_the_focus_on_its_chart(qapp):
    """A new chart window gets the focus on its chart area."""
    window = make_main()
    window.table.setFocus()
    window.table.opened.emit(window.table.shown_entries()[0])
    chart = window.charts[-1]
    assert chart.focusWidget() is chart.glw
    chart.close()
    window.close()


def test_opening_a_comparison_focuses_its_first_control(qapp):
    """A comparison window starts on its tick box."""
    window = make_main()
    window.table.selectAll()
    window.open_compare(window.table, window)
    compare = window.charts[-1]
    assert compare.focusWidget() is compare.rs_check
    compare.close()
    window.close()


def test_closing_a_chart_returns_the_focus_to_where_it_came_from(qapp):
    """After closing, the main window has the focus on the control that opened the chart."""
    window = make_main()
    window.activateWindow()
    window.table.setFocus()
    window.table.opened.emit(window.table.shown_entries()[0])
    chart = window.charts[-1]
    chart.close()
    qapp.processEvents()
    qapp.sendPostedEvents(None, 0)    # deferred deletes
    assert window.charts == []
    assert window.focusWidget() is window.table
    window.close()


def test_closing_returns_to_the_table_when_the_origin_is_gone(qapp):
    """If the control that had the focus is hidden by then, the table gets it."""
    window = make_main()
    window.activateWindow()
    window.compare_button.setEnabled(True)
    window.compare_button.setFocus()
    window.table.opened.emit(window.table.shown_entries()[0])
    window.compare_button.setEnabled(False)
    window.charts[-1].close()
    qapp.processEvents()
    qapp.sendPostedEvents(None, 0)
    assert window.focusWidget() is window.table
    window.close()


def test_restore_focus_with_no_origin_uses_the_fallback(qapp):
    """Without a remembered control the fallback gets the focus."""
    window = make_main()
    restore_focus(window, None, window.table)
    assert window.focusWidget() is window.table
    window.close()


def test_space_on_a_range_button_selects_that_range(qapp):
    """Tab to a range button and Space shows that range and marks only that button."""
    window = ChartWindow("A.AS", "Alpha", make_rows(800))
    window.show()
    assert QTest.qWaitForWindowActive(window)
    button = window.range_buttons["6M"]
    button.setFocus(Qt.TabFocusReason)
    QTest.keyClick(button, Qt.Key_Space)
    assert [k for k, b in window.range_buttons.items() if b.isChecked()] == ["6M"]
    left, right = window.price_plot.viewRange()[0]
    assert 150 * 86400 < right - left < 220 * 86400
    QTest.keyClick(button, Qt.Key_Space)     # again: still marked, not toggled off
    assert button.isChecked()
    window.close()


def test_tab_leaves_the_watchlist_table(qapp):
    """Tab moves out of the table instead of from cell to cell (no keyboard trap)."""
    window = make_main()
    assert not window.table.tabKeyNavigation()
    window.close()


def test_enter_opens_the_chart_of_the_current_row(qapp):
    """A keyboard user opens a chart with Enter on the row; the focus moves to the chart."""
    window = make_main()
    assert QTest.qWaitForWindowActive(window)
    window.table.setFocus(Qt.TabFocusReason)
    window.table.setCurrentIndex(window.proxy.index(1, 0))
    QTest.keyClick(window.table, Qt.Key_Return)
    assert len(window.charts) == 1
    assert window.charts[0].focusWidget() is window.charts[0].glw
    window.charts[0].close()
    window.close()


def test_enter_with_no_current_row_does_nothing(qapp):
    """Enter in an empty watchlist opens nothing."""
    window = MainWindow(lambda: [], load_prices=lambda s: make_rows())
    window.reload()
    window.show()
    window.table.setFocus()
    QTest.keyClick(window.table, Qt.Key_Return)
    assert window.charts == []
    window.close()
