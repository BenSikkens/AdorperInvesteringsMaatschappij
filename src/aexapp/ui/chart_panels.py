"""Chart windows with their own panels (task 72, variant 3).

Every chart opens in a window of its own, as in the plain main window, but the indicator
controls and the details of the stock are panels attached to that chart: they can be moved,
resized, floated and hidden, and the arrangement is saved in the settings and used by the
next chart window. The main window keeps everything else it does (update, compare, export,
watchlist choice, staleness banner).
"""

from __future__ import annotations

import html
from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import QByteArray, QPoint, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QDockWidget,
    QFrame,
    QLabel,
    QMainWindow,
    QScrollArea,
    QWidget,
)

from aexapp.chartdata import REFERENCE_SYMBOL
from aexapp.crossover import explain_crossover
from aexapp.relative import describe_relative
from aexapp.repository import PriceRow
from aexapp.ui.chart_window import ChartWindow, IndicatorStore
from aexapp.ui.focus_order import set_tab_order
from aexapp.ui.indicator_panel import PanelScroll
from aexapp.ui.main_window import MainWindow
from aexapp.ui.watchlist_model import format_change, format_drawdown
from aexapp.watchlist import WatchlistEntry
from aexapp.workspace import decode_layout, encode_layout

#: Shown in the details panel when the watchlist has no row for the stock.
NO_DETAILS = "No details are available for this stock."
#: How far each further open chart window is moved down and right, in pixels.
CASCADE_STEP = 32


@dataclass(frozen=True)
class LayoutChoice:
    """Callables that let the chart windows keep their arrangement between runs.

    :param load: Returns the saved text (see :mod:`aexapp.workspace`), or ``None``.
    :param save: Saves the text; returns ``False`` if it could not be stored.
    """

    load: Callable[[], str | None]
    save: Callable[[str], bool]


def details(entry: WatchlistEntry | None) -> list[tuple[str, str]]:
    """List the facts about one stock for the details panel, as label and value.

    :param entry: The watchlist row, or ``None`` when there is none.
    :returns: Pairs such as ``("Last close", "712.50 on 2026-12-24")``; empty for ``None``.
    """
    if entry is None:
        return []
    last = ("no data stored" if entry.last_close is None
            else f"{entry.last_close:,.2f}" + (f" on {entry.as_of}" if entry.as_of else ""))
    rows = [
        ("Stock", f"{entry.name} ({entry.symbol})"),
        ("Last close", last),
        ("Day change", format_change(entry.change_pct)),
    ]
    if entry.high_52w is not None and entry.low_52w is not None:
        rows.append(("52-week range", f"{entry.low_52w:,.2f} to {entry.high_52w:,.2f}"))
        rows.append(("Below 52-week high", format_drawdown(entry.drawdown_pct)))
    else:
        rows.append(("52-week range", "not enough history"))
    for label in ("1M", "3M", "1Y"):
        found = entry.relative.get(label)
        if found is not None:
            rows.append((f"Against the {entry.benchmark}, {label}",
                         describe_relative(entry.name, label, found, entry.benchmark)))
    if entry.crossover is not None:
        rows.append(("Moving average cross",
                     explain_crossover(entry.name, entry.crossover, entry.crossover_age)))
    return rows


def details_html(rows: list[tuple[str, str]]) -> str:
    """Turn :func:`details` into text for a label.

    :param rows: Label and value pairs.
    :returns: Rich text, one paragraph per pair; the "no details" hint when empty.
    """
    if not rows:
        return html.escape(NO_DETAILS)
    return "".join(f"<p><b>{html.escape(label)}</b><br>{html.escape(value)}</p>"
                   for label, value in rows)


def _scrolling(widget: QWidget) -> QScrollArea:
    """Wrap a widget in a scroll area that follows its width and has no frame."""
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.NoFrame)
    area.setWidget(widget)
    return area


class ChartPanelsWindow(QMainWindow):
    """A chart in a window of its own, with indicator and details panels attached.

    The window stands in for the :class:`~aexapp.ui.chart_window.ChartWindow` it holds: it
    has the same ``time_plot`` and ``focus_target``, so the main window links its axis and
    gives it the focus as it does for a plain chart.

    :param chart: A chart built with ``docked_controls=True``.
    :param entry: The watchlist row of the stock, for the details panel; ``None`` if none.
    :param layout_choice: Keeps the arrangement of the panels between runs; ``None`` uses
        the default arrangement every time.
    :param cascade: How many chart windows are open already; this one is moved that many
        steps down and right so that it does not hide them.
    """

    def __init__(self, chart: ChartWindow, entry: WatchlistEntry | None = None,
                 layout_choice: LayoutChoice | None = None, cascade: int = 0) -> None:
        """Put the chart in the middle and the two panels around it."""
        super().__init__()
        self.chart = chart
        self._layout_choice = layout_choice
        self.setWindowTitle(chart.windowTitle())
        self.resize(1250, 780)
        chart.setWindowFlags(Qt.Widget)
        self.setCentralWidget(chart)

        self.indicator_dock = self._dock("Indicators", "dock-indicators",
                                         PanelScroll(chart.controls_panel))
        self.details_label = QLabel(details_html(details(entry)))
        self.details_label.setWordWrap(True)
        self.details_label.setAlignment(Qt.AlignTop)
        self.details_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.details_label.setMargin(8)
        stock = entry is not None and entry.benchmark and entry.symbol != REFERENCE_SYMBOL
        symbol = entry.symbol if stock else ""
        self.details_label.setAccessibleName(
            f"Details of {symbol}" if symbol else "Details of the stock")
        self.details_dock = self._dock("Details", "dock-details", _scrolling(self.details_label))
        self.splitDockWidget(self.indicator_dock, self.details_dock, Qt.Vertical)
        self.resizeDocks([self.indicator_dock, self.details_dock], [350, 400], Qt.Vertical)
        self.resizeDocks([self.indicator_dock], [300], Qt.Horizontal)

        menu = self.menuBar().addMenu("&View")
        for dock in self.docks:
            menu.addAction(dock.toggleViewAction())
        menu.addSeparator()
        self.reset_action = menu.addAction("&Reset layout")
        self.reset_action.setToolTip("Put the panels back where they were at the first start.")
        self.reset_action.triggered.connect(self.reset_layout)

        self._shortcuts = [
            QShortcut(QKeySequence("Ctrl+2"), self, self._focus_chart),
            QShortcut(QKeySequence("Ctrl+3"), self, self._focus_indicators),
        ]
        set_tab_order([chart.focus_target, getattr(chart, "panel_scroll", None),
                       *chart.range_buttons.values(),
                       *chart.control_chain()])
        for dock in self.docks:
            dock.show()                 # so that saving the arrangement records them as shown
        self._default_state = self.saveState()
        self._restore_layout()
        if cascade:
            self.move(self.pos() + QPoint(CASCADE_STEP, CASCADE_STEP) * cascade)
        for dock in self.docks:
            dock.dockLocationChanged.connect(lambda _area: self.save_layout())
            dock.topLevelChanged.connect(lambda _floating: self.save_layout())
            dock.visibilityChanged.connect(self._visibility_changed)

    @property
    def docks(self) -> list[QDockWidget]:
        """The two panels: indicators and details."""
        return [self.indicator_dock, self.details_dock]

    @property
    def time_plot(self):
        """The chart's time plot, for the axis link."""
        return self.chart.time_plot

    @property
    def focus_target(self) -> QWidget:
        """The control that gets the focus when the window opens: the chart."""
        return self.chart.focus_target

    def _dock(self, title: str, name: str, widget: QWidget) -> QDockWidget:
        """Create one panel on the right of the chart.

        :param title: The words on its title bar.
        :param name: A stable name, so a saved arrangement can find it again.
        :param widget: What it holds.
        :returns: The panel.
        """
        dock = QDockWidget(title, self)
        dock.setObjectName(name)
        dock.setWidget(widget)
        dock.setAllowedAreas(Qt.AllDockWidgetAreas)
        self.addDockWidget(Qt.RightDockWidgetArea, dock)
        return dock

    # -- the arrangement -------------------------------------------------------------

    def save_layout(self) -> bool:
        """Save the arrangement of the panels and the window in the settings.

        :returns: ``True`` if it was saved (or there is nowhere to save it).
        """
        if self._layout_choice is None:
            return True
        text = encode_layout(bytes(self.saveState()), bytes(self.saveGeometry()))
        return bool(self._layout_choice.save(text))

    def _restore_layout(self) -> None:
        """Apply the saved arrangement; a missing or damaged one keeps the default."""
        if self._layout_choice is None:
            return
        try:
            saved = decode_layout(self._layout_choice.load())
        except Exception:  # noqa: BLE001 - a bad store must never stop the window opening
            saved = None
        if saved is None:
            return
        state, geometry = saved
        if not self.restoreState(QByteArray(state)):
            self.restoreState(self._default_state)
        self.restoreGeometry(QByteArray(geometry))

    def reset_layout(self) -> None:
        """Put the panels back in their first-start arrangement and save that."""
        for dock in self.docks:
            dock.setFloating(False)
        self.restoreState(self._default_state)
        self.save_layout()

    def _visibility_changed(self, _visible: bool) -> None:
        """Save when a panel was shown or hidden while the window is open."""
        if self.isVisible():
            self.save_layout()

    def closeEvent(self, event) -> None:  # noqa: N802
        """Save the arrangement before the window goes."""
        self.save_layout()
        super().closeEvent(event)

    # -- moving around ---------------------------------------------------------------

    def _go_to(self, widget: QWidget) -> None:
        """Show the panel that holds a widget if it is hidden, and give the widget the focus.

        :param widget: The widget, in one of the panels.
        """
        for dock in self.docks:
            if dock.isAncestorOf(widget) and not dock.isVisible():
                dock.show()
        widget.setFocus(Qt.ShortcutFocusReason)

    def _focus_chart(self) -> None:
        """Move the focus to the chart (Ctrl+2)."""
        self.focus_target.setFocus(Qt.ShortcutFocusReason)

    def _focus_indicators(self) -> None:
        """Move the focus to the first indicator control (Ctrl+3)."""
        self._go_to(next(
            widget for widget in self.chart.control_chain()
            if widget.isVisibleTo(self.chart.controls_panel)))


class ChartPanelsMainWindow(MainWindow):
    """The main window whose charts open in :class:`ChartPanelsWindow` windows.

    Takes the same arguments as :class:`~aexapp.ui.main_window.MainWindow`, plus:

    :param layout_choice: Keeps the arrangement of the chart panels between runs; ``None``
        uses the default arrangement every time.
    """

    def __init__(self, *args, layout_choice: LayoutChoice | None = None, **kwargs) -> None:
        """Remember where the arrangement is kept."""
        super().__init__(*args, **kwargs)
        self._layout_choice = layout_choice

    def entry_for(self, symbol: str) -> WatchlistEntry | None:
        """Find the watchlist row of a stock.

        :param symbol: Ticker.
        :returns: The row, or ``None`` if the watchlist has none.
        """
        return next((e for e in self.model.entries() if e.symbol == symbol), None)

    def _make_chart(
        self, symbol: str, name: str, rows: list[PriceRow],
        entry: WatchlistEntry | None = None,
    ) -> QWidget:
        """Build a chart window with its panels attached.

        :param symbol: Ticker.
        :param name: Display name.
        :param rows: Its stored prices.
        :param entry: Its row, if one was opened.
        :returns: The window, not yet shown.
        """
        entry = entry or self.entry_for(symbol)
        store: IndicatorStore | None = self._indicator_store
        chart = ChartWindow(symbol, name, rows, store, docked_controls=True,
                            currency=self.currency_of(symbol, entry),
                            language_choice=self._language_choice,
                            open_settings=self._settings_opener(), custom=self.custom)
        return ChartPanelsWindow(chart, entry, self._layout_choice,
                                 cascade=len(self.charts) % 6)
