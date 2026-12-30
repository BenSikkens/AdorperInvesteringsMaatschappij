"""Comparison chart: several instruments as lines rebased to 100."""

from __future__ import annotations

import pyqtgraph as pg
from PySide6.QtCore import QPointF, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from aexapp.chartdata import RANGES, REFERENCE_SYMBOL, Bars, RebasedSeries, range_start, rebase
from aexapp.colours import (
    CHART_AXIS,
    CHART_BACKGROUND,
    CHART_REFERENCE,
    COMPARE_PALETTE,
)
from aexapp.relative import relative_strength_lines
from aexapp.repository import PriceRow
from aexapp.ui.focus_order import RANGE_BUTTON_STYLE, mark_only, set_tab_order

#: Dash styles of the compared stocks. A dashed line is left out: that is the index.
STYLES = (Qt.SolidLine, Qt.DashDotLine, Qt.DotLine, Qt.DashDotDotLine)


def line_style(number: int) -> tuple[str, Qt.PenStyle]:
    """Return the colour and dash style of a compared stock.

    Stocks differ in style as well as colour, so they stay apart for a colour-blind reader.

    :param number: The place of the stock among the lines, from 0; the index does not count.
    :returns: The colour and the dash style.
    """
    return (COMPARE_PALETTE[number % len(COMPARE_PALETTE)], STYLES[number % len(STYLES)])


_STYLE_CHECKED = RANGE_BUTTON_STYLE


class CompareWindow(QWidget):
    """Lines rebased to 100 on one date, with a legend, end labels and a hover read-out.

    The reference (an index) is drawn as a thick dashed dark line, the others in
    a colour and dash style of their own, and every line carries its ticker at its end, so
    lines are never told apart by colour alone. A tick box adds a panel with the relative
    strength of each stock against that index. The window gets plain price rows and knows
    nothing about the database.

    :param series: ``(symbol, name, rows)`` for each instrument; the reference
        should come first. Instruments without rows are left out and listed.
    :param parent: Optional Qt parent.
    :param reference: Ticker of the index among ``series``.
    :param reference_label: What that index is called.
    """

    def __init__(self, series: list[tuple[str, str, list[PriceRow]]],
                 parent: QWidget | None = None, reference: str = REFERENCE_SYMBOL,
                 reference_label: str = "AEX") -> None:
        """Build the plot and range buttons."""
        super().__init__(parent)
        #: Ticker and name of the index the other lines are measured against.
        self.reference = reference
        self.reference_label = reference_label
        self.setWindowTitle("Compare: " + ", ".join(symbol for symbol, _, _ in series))
        self.resize(1000, 600)
        self._names = {symbol: name for symbol, name, _ in series}
        self.missing = [symbol for symbol, _, rows in series if not rows]
        self._bars = {symbol: Bars.from_rows(rows) for symbol, _, rows in series if rows}
        self.lines: list[RebasedSeries] = []
        #: Each stock's relative strength line against the index (start = 100), by ticker.
        self.relative: dict[str, object] = {}
        self._colours: dict[str, str] = {}
        self._styles: dict[str, Qt.PenStyle] = {}
        self._rs_items: list[object] = []
        self._rs_on = False
        self._range = "1Y"
        self._setting_range = False
        self.range_buttons: dict[str, QPushButton] = {}

        self.readout = QLabel()
        self.readout.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.rs_check = QCheckBox(
            f"Relative strength vs {reference_label}".replace("&", "&&"))
        self.rs_check.setToolTip(
            f"Shows each stock divided by the {reference_label}, starting at 100. A line that "
            f"rises means the stock is doing better than the {reference_label}; a line that "
            "falls, worse."
        )
        self.rs_check.setAccessibleDescription(self.rs_check.toolTip())
        self.rs_check.toggled.connect(self.set_relative_strength)
        top = QHBoxLayout()
        top.addWidget(self.rs_check)
        top.addWidget(self.readout, 1)
        for label in RANGES:
            button = QPushButton(label)
            button.setCheckable(True)
            button.setFixedWidth(48)
            button.setStyleSheet(_STYLE_CHECKED)
            button.clicked.connect(lambda _=False, key=label: self.select_range(key))
            top.addWidget(button)
            self.range_buttons[label] = button
        layout = QVBoxLayout(self)
        layout.addLayout(top)
        set_tab_order([self.rs_check, *self.range_buttons.values()])

        self.glw = pg.GraphicsLayoutWidget()
        self.glw.setBackground(CHART_BACKGROUND)
        # The comparison has no chart keys yet, so Tab must not stop on an unmarked chart.
        self.glw.setFocusPolicy(Qt.NoFocus)
        layout.addWidget(self.glw)
        self.plot = self.glw.addPlot(row=0, col=0, axisItems={"bottom": pg.DateAxisItem()})
        self.rs_plot = self.glw.addPlot(row=1, col=0, axisItems={"bottom": pg.DateAxisItem()})
        self.rs_plot.setXLink(self.plot)
        self.rs_plot.showGrid(x=True, y=True, alpha=0.2)
        self.rs_plot.setLabel("left", f"vs {reference_label} (start = 100)")
        self.rs_plot.setMouseEnabled(x=True, y=False)
        self.rs_plot.vb.setAutoVisible(y=True)
        self.rs_plot.addItem(pg.InfiniteLine(
            pos=100, angle=0, movable=False, pen=pg.mkPen(CHART_AXIS, width=1, style=Qt.DashLine)),
            ignoreBounds=True)
        for axis in ("left", "bottom"):
            self.rs_plot.getAxis(axis).setPen(CHART_AXIS)
            self.rs_plot.getAxis(axis).setTextPen(CHART_AXIS)
        self.glw.ci.layout.setRowStretchFactor(0, 3)
        self.set_relative_strength(False)
        self.plot.showGrid(x=True, y=True, alpha=0.2)
        self.plot.setLabel("left", "Rebased (start = 100)")
        for axis in ("left", "bottom"):
            self.plot.getAxis(axis).setPen(CHART_AXIS)
            self.plot.getAxis(axis).setTextPen(CHART_AXIS)
        self.plot.setMouseEnabled(x=True, y=False)
        self.plot.vb.setAutoVisible(y=True)  # the value axis follows the visible part
        self.legend = self.plot.addLegend(offset=(10, 10), labelTextColor=CHART_AXIS)
        self._vline = pg.InfiniteLine(angle=90, movable=False,
                                      pen=pg.mkPen(CHART_REFERENCE, style=Qt.DashLine))
        self.plot.addItem(self._vline, ignoreBounds=True)
        self._vline.hide()
        self.plot.scene().sigMouseMoved.connect(self._on_mouse_moved)
        self.plot.sigXRangeChanged.connect(self._on_x_range_changed)
        self.select_range("1Y")

    @property
    def focus_target(self) -> QWidget:
        """The control that gets the focus when the window opens."""
        return self.rs_check

    @property
    def time_plot(self):
        """The plot whose time axis can be linked."""
        return self.plot

    def select_range(self, label: str) -> None:
        """Rebase to 100 at the start of a range and redraw.

        :param label: A key of :data:`aexapp.chartdata.RANGES`, such as ``"1Y"``.
        """
        self._range = label
        mark_only(self.range_buttons.values(), self.range_buttons[label])
        last = max((b.dates[-1] for b in self._bars.values()), default=None)
        start = range_start(last, label) if last else None
        self.lines = rebase(self._bars, start)
        self._draw()

    def _draw(self) -> None:
        """Redraw all lines for :attr:`lines`."""
        self.plot.clear()
        self.legend.clear()
        self.plot.addItem(self._vline, ignoreBounds=True)
        self._vline.hide()
        if len(self.lines) < 2:
            self._explain_missing()
            return
        self._colours = {}
        self._styles = {}
        stocks = 0
        for line in self.lines:
            reference = line.symbol == self.reference
            if reference:
                pen = pg.mkPen(CHART_AXIS, width=3, style=Qt.DashLine)
            else:
                colour, style = line_style(stocks)
                stocks += 1
                pen = pg.mkPen(colour, width=2, style=style)
            self._colours[line.symbol] = pen.color().name()
            self._styles[line.symbol] = pen.style()
            item = self.plot.plot(line.x, line.values, pen=pen, name=line.symbol)
            item.setClipToView(True)
            label = pg.TextItem(line.symbol, color=pen.color(),
                                anchor=(0, 0.5))
            label.setPos(float(line.x[-1]), float(line.values[-1]))
            self.plot.addItem(label, ignoreBounds=True)
        self._setting_range = True
        try:
            x0, x1 = float(self.lines[0].x[0]), float(self.lines[0].x[-1])
            span = (x1 - x0) * 0.08  # room on the right for the end labels
            self.plot.setXRange(x0, x1 + span, padding=0)
            self.plot.enableAutoRange(axis="y")
        finally:
            self._setting_range = False
        self._draw_relative_strength()
        self.show_day(len(self.lines[0].dates) - 1)

    def set_relative_strength(self, on: bool) -> None:
        """Show or hide the relative strength panel under the main chart.

        :param on: ``True`` to show each stock's line against the index.
        """
        self._rs_on = bool(on)
        self.rs_check.blockSignals(True)
        self.rs_check.setChecked(self._rs_on)
        self.rs_check.blockSignals(False)
        self.rs_plot.setVisible(self._rs_on)
        self.glw.ci.layout.setRowStretchFactor(1, 1 if self._rs_on else 0)
        self.rs_plot.setMaximumHeight(16777215 if self._rs_on else 0)
        self.plot.showAxis("bottom", not self._rs_on)
        if self.lines:
            self.show_day(len(self.lines[0].dates) - 1)

    def _draw_relative_strength(self) -> None:
        """Compute and draw each stock's line against the index for :attr:`lines`."""
        for item in self._rs_items:
            self.rs_plot.removeItem(item)
        self._rs_items = []
        self.relative = relative_strength_lines(self.lines, self.reference)
        x = self.lines[0].x
        for symbol, values in self.relative.items():
            colour = self._colours[symbol]
            line = self.rs_plot.plot(x, values, pen=pg.mkPen(colour, width=2,
                                                      style=self._styles[symbol]))
            line.setClipToView(True)
            label = pg.TextItem(symbol, color=colour, anchor=(0, 0.5))
            label.setPos(float(x[-1]), float(values[-1]))
            self.rs_plot.addItem(label, ignoreBounds=True)
            self._rs_items += [line, label]
        self.rs_plot.enableAutoRange(axis="y")

    def _explain_missing(self) -> None:
        """Say why nothing is drawn."""
        if self.missing:
            names = ", ".join(self.missing)
            self.readout.setText(f"No stored data for {names}; nothing to compare.")
        else:
            self.readout.setText("There is no day on which all of these have a price.")

    def show_day(self, i: int) -> None:
        """Put each line's value on the ``i``-th day in the read-out.

        :param i: Index into the lines' dates.
        """
        first = self.lines[0]
        parts = [first.dates[i].isoformat()]
        for line in self.lines:
            parts.append(f"{line.symbol} {line.values[i]:,.1f}")
        if self._rs_on:
            parts.append(f"| vs {self.reference_label}:")
            parts.extend(f"{symbol} {values[i]:,.1f}" for symbol, values in self.relative.items())
        text = "   ".join(parts)
        if self.missing:
            text += f"   (no data: {', '.join(self.missing)})"
        self.readout.setText(text)

    def _on_mouse_moved(self, pos: QPointF) -> None:
        """Follow the mouse with a vertical line and the day's values."""
        if len(self.lines) < 2 or not self.plot.sceneBoundingRect().contains(pos):
            self._vline.hide()
            return
        x = self.plot.vb.mapSceneToView(pos).x()
        first = self.lines[0]
        i = int(abs(first.x - x).argmin())
        self._vline.setPos(float(first.x[i]))
        self._vline.show()
        self.show_day(i)

    def _on_x_range_changed(self) -> None:
        """Clear the range buttons when the user zooms or pans by hand."""
        if not self._setting_range:
            mark_only(self.range_buttons.values(), None)
