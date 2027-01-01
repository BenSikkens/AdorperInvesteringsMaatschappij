"""Tests for chart windows with attached panels, variant 3 of task 72 (offscreen Qt)."""

import json
import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import IndicatorSettings  # noqa: E402
from aexapp.crossover import GOLDEN, Crossover  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.settings import Settings  # noqa: E402
from aexapp.ui.chart_panels import (  # noqa: E402
    NO_DETAILS,
    ChartPanelsMainWindow,
    ChartPanelsWindow,
    LayoutChoice,
    details,
    details_html,
)
from aexapp.ui.chart_window import ChartWindow  # noqa: E402
from aexapp.watchlist import WatchlistEntry  # noqa: E402
from aexapp.workspace import LAYOUT_VERSION, decode_layout, encode_layout  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def make_rows(count=120, symbol="A.AS"):
    """Build ``count`` days of rising made-up prices.

    :param count: Number of days.
    :param symbol: The ticker of the rows.
    :returns: The rows, oldest first.
    """
    start = date(2026, 1, 1)
    return [PriceRow(symbol, start + timedelta(days=i), 10 + i / 10, 11 + i / 10, 9 + i / 10,
                     10 + i / 10, 10 + i / 10, 1000) for i in range(count)]


def entries():
    """Return a three-row watchlist: the AEX and two stocks."""
    return [WatchlistEntry("^AEX", "AEX", 900.0, 0.5, date(2026, 12, 21)),
            WatchlistEntry("A.AS", "Alpha", 5.0, 3.0, date(2026, 12, 21), high_52w=8.0,
                           low_52w=4.0, drawdown_pct=37.5),
            WatchlistEntry("B.AS", "Beta", 7.0, -1.0, date(2026, 12, 21))]


class MemoryStore:
    """A layout store that keeps the text in memory."""

    def __init__(self, text=None):
        """Start with ``text`` saved (or nothing)."""
        self.text = text
        self.saves = 0

    def choice(self):
        """Return the :class:`LayoutChoice` that reads and writes this store."""
        return LayoutChoice(load=lambda: self.text, save=self.save)

    def save(self, text):
        """Keep the text.

        :param text: The saved arrangement.
        :returns: ``True``.
        """
        self.text = text
        self.saves += 1
        return True


def make_panels(entry=None, store=None, cascade=0):
    """Build a chart window with panels, shown.

    :param entry: The watchlist row for the details, or ``None``.
    :param store: Where the arrangement is kept, or ``None``.
    :param cascade: Passed on to the window.
    :returns: The window.
    """
    chart = ChartWindow("A.AS", "Alpha", make_rows(), docked_controls=True)
    window = ChartPanelsWindow(chart, entry, store.choice() if store else None, cascade)
    window.show()
    QApplication.processEvents()
    return window


def make_main(store=None):
    """Build the main window with three rows and a price loader, shown.

    :param store: Where the arrangement is kept, or ``None``.
    :returns: The window.
    """
    window = ChartPanelsMainWindow(
        entries, load_prices=lambda symbol: make_rows(symbol=symbol),
        layout_choice=store.choice() if store else None)
    window.reload()
    window.show()
    QApplication.processEvents()
    return window


def close_all(window):
    """Close a main window and the chart windows it opened, letting Qt finish.

    :param window: The main window.
    """
    QApplication.processEvents()
    for chart in list(window.charts):
        chart.close()
    QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    QApplication.processEvents()
    window.close()


# -- Qt-free parts -------------------------------------------------------------------------


def test_the_layout_text_round_trips():
    """What is encoded decodes to the same two byte strings."""
    text = encode_layout(b"\x00\x01state", b"geometry\xff")
    assert json.loads(text)["version"] == LAYOUT_VERSION
    assert decode_layout(text) == (b"\x00\x01state", b"geometry\xff")


@pytest.mark.parametrize("value", [
    None, 5, [], "", "not json", "[]", '{"version": 99, "state": "AA==", "geometry": "AA=="}',
    '{"version": 1}', '{"version": 1, "state": "***", "geometry": "AA=="}',
    '{"version": 1, "state": "", "geometry": "AA=="}',
    '{"version": 1, "state": 7, "geometry": "AA=="}',
])
def test_a_damaged_layout_means_the_default(value):
    """Anything that is not a valid arrangement gives ``None``, never an error."""
    assert decode_layout(value) is None


def test_settings_keep_the_layout_and_ignore_a_wrong_type(tmp_path):
    """The text is stored as it is; a number in the file is ignored."""
    path = tmp_path / "settings.json"
    settings = Settings(path)
    assert settings.chart_layout is None
    assert settings.set_chart_layout("abc")
    assert Settings(path).chart_layout == "abc"
    path.write_text(json.dumps({"chart_layout": 42}))
    assert Settings(path).chart_layout is None


def test_details_lists_the_facts_in_words():
    """The details of a stock name its close, change, range and a recent cross."""
    entry = WatchlistEntry("A.AS", "Alpha", 5.0, -1.5, date(2026, 12, 21), high_52w=8.0,
                           low_52w=4.0, drawdown_pct=37.5,
                           crossover=Crossover(GOLDEN, 5, date(2026, 12, 18)),
                           crossover_age=1)
    rows = dict(details(entry))
    assert rows["Stock"] == "Alpha (A.AS)"
    assert rows["Last close"] == "5.00 on 2026-12-21"
    assert rows["Day change"] == "▼ -1.50%"
    assert rows["52-week range"] == "4.00 to 8.00"
    assert rows["Below 52-week high"] == "-37.50%"
    assert "1 trading day ago" in rows["Moving average cross"]


def test_details_of_a_stock_without_data_and_of_nothing():
    """No data and no row both give a plain sentence, not an error."""
    rows = dict(details(WatchlistEntry("A.AS", "Alpha", None, None, None)))
    assert rows["Last close"] == "no data stored"
    assert rows["52-week range"] == "not enough history"
    assert details(None) == []
    assert details_html([]) == NO_DETAILS


def test_details_html_escapes_the_text():
    """A name with markup in it is shown as text."""
    html = details_html([("Stock", "<b>x</b> & y")])
    assert "&lt;b&gt;x&lt;/b&gt; &amp; y" in html and "<b>x</b>" not in html


# -- chart controls in a panel ------------------------------------------------------------


def test_a_docked_chart_leaves_its_list_to_the_host(qapp):
    """A docked chart hands the list over; a plain one scrolls it beside the chart."""
    window = ChartWindow("A.AS", "Alpha", make_rows(), docked_controls=True)
    assert window.controls_area is None
    window.controls_panel.show()
    assert window.controls_panel.isAncestorOf(window.rsi_check)
    assert window.rsi_check.isVisible() and window.band_check.isVisible()
    window.close()
    plain = ChartWindow("A.AS", "Alpha", make_rows())
    assert plain.controls_area.widget() is plain.controls_panel
    plain.close()


# -- the chart window with panels --------------------------------------------------------


def test_the_chart_is_in_the_middle_with_two_panels_attached(qapp):
    """Indicators and details are panels of the chart's own window."""
    entry = entries()[1]
    window = make_panels(entry)
    assert window.isWindow() and window.centralWidget() is window.chart
    assert [d.windowTitle() for d in window.docks] == ["Indicators", "Details"]
    assert all(d.isVisible() for d in window.docks)
    assert window.indicator_dock.isAncestorOf(window.chart.sma_check)
    assert window.windowTitle() == "Alpha (A.AS)"
    assert "Alpha (A.AS)" in window.details_label.text()
    assert "4.00 to 8.00" in window.details_label.text()
    assert window.details_label.accessibleName() == "Details of A.AS"
    window.close()


def test_the_window_stands_in_for_its_chart(qapp):
    """The main window links the axis and sets the focus through these two."""
    window = make_panels()
    assert window.time_plot is window.chart.time_plot
    assert window.focus_target is window.chart.glw
    window.close()


def test_a_stock_without_a_watchlist_row_says_so(qapp):
    """The details panel gives a plain sentence when there is no row."""
    window = make_panels(None)
    assert NO_DETAILS in window.details_label.text()
    assert window.details_label.accessibleName() == "Details of the stock"
    window.close()


def test_indicator_controls_work_from_the_panel(qapp):
    """Ticking a box in the panel changes the chart."""
    window = make_panels()
    window.chart.rsi_check.click()
    assert window.chart.rsi.on and window.chart.rsi_plot.isVisible()
    window.close()


def test_tab_goes_from_the_chart_to_the_ranges_to_the_controls(qapp):
    """One chain through the chart, the range buttons and the panel's controls."""
    window = make_panels()
    chart = window.chart
    ranges = list(chart.range_buttons.values())
    step, hops = chart.glw, 0
    while step is not ranges[0] and hops < 6:     # the chart's own viewport comes first
        step, hops = step.nextInFocusChain(), hops + 1
    assert step is ranges[0]
    assert ranges[0].nextInFocusChain() is ranges[1]
    step = ranges[-1].nextInFocusChain()
    while not step.focusPolicy() & Qt.TabFocus or not step.isVisible() \
            or step.objectName().startswith("qt_dockwidget"):
        step = step.nextInFocusChain()        # Tab passes over what takes no focus
    assert step is chart.sma_check
    window.close()


def test_the_view_menu_hides_and_shows_each_panel(qapp):
    """Each panel has a tick in the View menu; hiding is undone from there."""
    window = make_panels()
    action = window.indicator_dock.toggleViewAction()
    assert action.isChecked()
    action.trigger()
    assert not window.indicator_dock.isVisible()
    action.trigger()
    assert window.indicator_dock.isVisible()
    window.close()


def test_ctrl_3_shows_a_hidden_panel_and_focuses_its_first_control(qapp):
    """Ctrl+3 is a way back to the indicators, even when the panel was closed."""
    window = make_panels()
    window.activateWindow()
    QTest.qWaitForWindowActive(window)
    window.indicator_dock.hide()
    QTest.keyClick(window, Qt.Key_3, Qt.ControlModifier)
    assert window.indicator_dock.isVisible()
    assert window.chart.sma_check.hasFocus()
    QTest.keyClick(window, Qt.Key_2, Qt.ControlModifier)
    assert window.chart.glw.hasFocus()
    window.close()


# -- the arrangement ------------------------------------------------------------------------


def test_the_arrangement_is_saved_and_the_next_window_uses_it(qapp):
    """Hide a panel and move the other: a new chart window opens the same way."""
    store = MemoryStore()
    first = make_panels(store=store)
    first.indicator_dock.hide()
    first.addDockWidget(Qt.BottomDockWidgetArea, first.details_dock)
    QApplication.processEvents()
    first.close()
    assert store.saves >= 1 and decode_layout(store.text) is not None

    second = make_panels(store=store)
    assert not second.indicator_dock.isVisible()
    assert second.dockWidgetArea(second.details_dock) == Qt.BottomDockWidgetArea
    second.close()


def test_reset_layout_puts_the_panels_back(qapp):
    """View, Reset layout restores the first-start arrangement and saves it."""
    store = MemoryStore()
    window = make_panels(store=store)
    window.indicator_dock.hide()
    window.addDockWidget(Qt.BottomDockWidgetArea, window.details_dock)
    window.reset_action.trigger()
    QApplication.processEvents()
    assert window.indicator_dock.isVisible()
    assert window.dockWidgetArea(window.details_dock) == Qt.RightDockWidgetArea
    window.close()


@pytest.mark.parametrize("text", [None, "garbage", '{"version": 1, "state": "AAAA", '
                                                    '"geometry": "AAAA"}'])
def test_a_damaged_saved_arrangement_keeps_the_default(qapp, text):
    """Unusable text never stops the window opening."""
    window = make_panels(store=MemoryStore(text))
    assert all(d.isVisible() for d in window.docks)
    window.close()


def test_a_store_that_raises_does_not_stop_the_window(qapp):
    """Loading may fail; the window still opens with the default arrangement."""
    def boom():
        raise OSError("disk gone")
    chart = ChartWindow("A.AS", "Alpha", make_rows(), docked_controls=True)
    window = ChartPanelsWindow(chart, None, LayoutChoice(load=boom, save=lambda t: False))
    window.show()
    assert all(d.isVisible() for d in window.docks)
    assert window.save_layout() is False
    window.close()


def test_without_a_store_nothing_is_saved(qapp):
    """No layout choice: saving is a quiet success."""
    window = make_panels()
    assert window.save_layout() is True
    window.close()


# -- in the main window -----------------------------------------------------------------------


def test_every_chart_opens_in_a_window_of_its_own(qapp):
    """Two stocks give two separate windows, each with its own panels and details."""
    window = make_main()
    window.table.opened.emit(window.table.shown_entries()[1])
    window.table.opened.emit(window.table.shown_entries()[2])
    first, second = window.charts
    assert isinstance(first, ChartPanelsWindow) and isinstance(second, ChartPanelsWindow)
    assert first.isWindow() and second.isWindow() and first is not second
    assert first.windowTitle() != second.windowTitle()
    assert "Alpha" in first.details_label.text() or "Beta" in first.details_label.text()
    assert first.chart.controls_panel is not second.chart.controls_panel
    close_all(window)


def test_details_belong_to_the_chart_they_are_attached_to(qapp):
    """The details name the stock of their own chart, whichever row is selected."""
    window = make_main()
    names = {window.proxy.index(r, 1).data(): r for r in range(3)}
    window.table.opened.emit(window.table.shown_entries()[names["A.AS"]])
    window.table.opened.emit(window.table.shown_entries()[names["B.AS"]])
    first, second = window.charts
    assert "Alpha (A.AS)" in first.details_label.text()
    assert "Beta (B.AS)" in second.details_label.text()
    close_all(window)


def test_chart_windows_are_cascaded_and_the_axes_linked(qapp):
    """Each further window is shifted so it does not hide the one before; zoom is linked."""
    window = make_main()
    window.table.opened.emit(window.table.shown_entries()[1])
    window.table.opened.emit(window.table.shown_entries()[2])
    first, second = window.charts
    assert second.pos() != first.pos()
    assert id(first.time_plot) in window.linker._plots
    assert id(second.time_plot) in window.linker._plots
    close_all(window)


def test_closing_a_chart_window_forgets_it(qapp):
    """The main window drops the closed chart and the axis link."""
    window = make_main()
    window.table.opened.emit(window.table.shown_entries()[1])
    chart = window.charts[-1]
    plot = chart.time_plot
    QApplication.processEvents()
    chart.close()
    QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    QApplication.processEvents()
    assert window.charts == [] and id(plot) not in window.linker._plots
    window.close()


def test_the_comparison_still_opens_as_its_own_window(qapp):
    """Only single charts get panels; a comparison is the plain window."""
    window = make_main()
    window.table.selectRow(1)
    window.compare_button.click()
    compare = window.charts[-1]
    assert not isinstance(compare, ChartPanelsWindow) and compare.isWindow()
    close_all(window)


def test_the_arrangement_is_shared_between_chart_windows(qapp):
    """What one chart window saves is what the next chart window opens with."""
    store = MemoryStore()
    window = make_main(store)
    window.table.opened.emit(window.table.shown_entries()[1])
    first = window.charts[-1]
    first.details_dock.hide()
    QApplication.processEvents()
    window.table.opened.emit(window.table.shown_entries()[2])
    assert not window.charts[-1].details_dock.isVisible()
    close_all(window)


def test_the_indicator_choice_is_still_shared_through_the_store(qapp):
    """The panel's boxes are the chart's own, so the indicator store keeps working."""
    saved = []

    class Store:
        """Remember what was saved."""

        load = staticmethod(IndicatorSettings)
        save = staticmethod(saved.append)

    window = ChartPanelsMainWindow(
        entries, load_prices=lambda symbol: make_rows(symbol=symbol), indicator_store=Store())
    window.reload()
    window.table.opened.emit(window.table.shown_entries()[1])
    window.charts[-1].chart.rsi_check.click()
    assert saved and saved[-1].rsi.on
    close_all(window)
