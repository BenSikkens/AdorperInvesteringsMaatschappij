"""Candlestick chart with a volume panel for one instrument."""

from __future__ import annotations

import pyqtgraph as pg
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainter, QPicture
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from aexapp.chartdata import Bars
from aexapp.repository import PriceRow

DAY = 86400.0
UP_COLOUR = "#0b6b2d"
DOWN_COLOUR = "#a4121f"


class CandlestickItem(pg.GraphicsObject):
    """Draws candles from :class:`~aexapp.chartdata.Bars`.

    Rising days are drawn hollow and falling days filled, so direction does not
    depend on colour alone. The whole history is drawn once into a
    :class:`QPicture`, which keeps zooming and panning smooth.

    :param bars: The data to draw.
    """

    def __init__(self, bars: Bars) -> None:
        """Pre-render the candles."""
        super().__init__()
        self._picture = QPicture()
        self._bounds = QRectF()
        self._render(bars)

    def _render(self, bars: Bars) -> None:
        """Paint every candle into the cached picture."""
        painter = QPainter(self._picture)
        half = DAY * 0.3
        for x, o, h, lo, c in zip(bars.x, bars.open, bars.high, bars.low, bars.close,
                                  strict=True):
            rising = c >= o
            colour = UP_COLOUR if rising else DOWN_COLOUR
            pen = pg.mkPen(colour, width=1)
            pen.setCosmetic(True)
            painter.setPen(pen)
            painter.setBrush(pg.mkBrush("#ffffff") if rising else pg.mkBrush(colour))
            painter.drawLine(QPointF(x, lo), QPointF(x, h))
            painter.drawRect(QRectF(x - half, o, 2 * half, c - o))
        painter.end()
        if len(bars):
            low, high = float(bars.low.min()), float(bars.high.max())
            left, right = float(bars.x[0]) - DAY, float(bars.x[-1]) + DAY
            self._bounds = QRectF(left, low, right - left, high - low)

    def paint(self, painter: QPainter, *args) -> None:
        """Draw the cached picture."""
        painter.drawPicture(0, 0, self._picture)

    def boundingRect(self) -> QRectF:  # noqa: N802
        """Return the area covered by all candles."""
        return self._bounds


class ChartWindow(QWidget):
    """Window with candles on top, volume below and a hover read-out.

    The window gets plain price rows; it knows nothing about the database.

    :param symbol: Ticker, shown in the title.
    :param name: Display name.
    :param rows: Stored daily prices of this instrument.
    :param parent: Optional Qt parent.
    """

    def __init__(self, symbol: str, name: str, rows: list[PriceRow],
                 parent: QWidget | None = None) -> None:
        """Build the plots and connect the hover."""
        super().__init__(parent)
        self.setWindowTitle(f"{name} ({symbol})")
        self.resize(1000, 640)
        self.bars = Bars.from_rows(rows)
        self.readout = QLabel()
        self.readout.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout = QVBoxLayout(self)
        layout.addWidget(self.readout)
        if not len(self.bars):
            self.readout.setText(f"No data stored for {symbol}.")
            self.price_plot = self.volume_plot = None
            return

        self.glw = pg.GraphicsLayoutWidget()
        self.glw.setBackground("#ffffff")
        layout.addWidget(self.glw)
        self.price_plot = self.glw.addPlot(row=0, col=0,
                                           axisItems={"bottom": pg.DateAxisItem()})
        self.volume_plot = self.glw.addPlot(row=1, col=0,
                                            axisItems={"bottom": pg.DateAxisItem()})
        self.glw.ci.layout.setRowStretchFactor(0, 3)
        self.glw.ci.layout.setRowStretchFactor(1, 1)
        self.volume_plot.setXLink(self.price_plot)
        self.price_plot.hideAxis("bottom")
        for plot in (self.price_plot, self.volume_plot):
            plot.showGrid(x=True, y=True, alpha=0.2)
            plot.setMouseEnabled(x=True, y=False)  # pan/zoom in time; y follows the data
            plot.setClipToView(True)
            for axis in ("left", "bottom"):
                plot.getAxis(axis).setPen("#333333")
                plot.getAxis(axis).setTextPen("#333333")
        self.price_plot.setLabel("left", "Price (EUR)")
        self.volume_plot.setLabel("left", "Volume")

        self.price_plot.addItem(CandlestickItem(self.bars))
        if self.bars.has_volume:
            bars = self.bars
            self.volume_plot.addItem(pg.BarGraphItem(
                x=bars.x, height=bars.volume, width=DAY * 0.6, brush="#7a8aa0", pen=None))
        else:
            self.volume_plot.setLabel("left", "Volume (none)")

        self._vline = pg.InfiniteLine(angle=90, movable=False,
                                      pen=pg.mkPen("#888888", style=Qt.DashLine))
        self.price_plot.addItem(self._vline, ignoreBounds=True)
        self._vline.hide()
        self.price_plot.scene().sigMouseMoved.connect(self._on_mouse_moved)
        self.price_plot.sigXRangeChanged.connect(self._fit_y)
        self.show_bar(len(self.bars) - 1)
        self.show_range(self.bars.x[max(0, len(self.bars) - 250)] - DAY, self.bars.x[-1] + DAY)

    def show_range(self, start: float, end: float) -> None:
        """Show a time window (timestamps); the full history stays zoomable.

        :param start: Left edge.
        :param end: Right edge.
        """
        self.price_plot.setXRange(start, end, padding=0)

    def show_bar(self, i: int) -> None:
        """Put the figures of bar ``i`` in the read-out line.

        :param i: Bar index.
        """
        self.readout.setText(self.bars.describe(i))

    def _on_mouse_moved(self, pos: QPointF) -> None:
        """Follow the mouse over either plot with a vertical line and the bar's figures."""
        for plot in (self.price_plot, self.volume_plot):
            if plot.sceneBoundingRect().contains(pos):
                x = plot.vb.mapSceneToView(pos).x()
                i = self.bars.nearest(x)
                if i is not None:
                    self._vline.setPos(self.bars.x[i])
                    self._vline.show()
                    self.show_bar(i)
                return
        self._vline.hide()

    def _fit_y(self) -> None:
        """Scale both value axes to the bars that are visible."""
        x0, x1 = self.price_plot.viewRange()[0]
        mask = (self.bars.x >= x0) & (self.bars.x <= x1)
        if not mask.any():
            return
        low, high = self.bars.low[mask].min(), self.bars.high[mask].max()
        pad = (high - low) * 0.05 or 1.0
        self.price_plot.setYRange(low - pad, high + pad, padding=0)
        top = self.bars.volume[mask].max()
        if top > 0:
            self.volume_plot.setYRange(0, top * 1.05, padding=0)
