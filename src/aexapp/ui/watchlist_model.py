"""Table model for the watchlist."""

from __future__ import annotations

from PySide6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QPointF,
    QSortFilterProxyModel,
    Qt,
)
from PySide6.QtGui import QBrush, QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QStyle, QStyledItemDelegate

from aexapp import colours, rendering
from aexapp.crossover import GOLDEN, explain_crossover
from aexapp.relative import describe_relative
from aexapp.watchlist import WatchlistEntry

COLUMNS = (
    "Name", "Symbol", "Last close", "Change", "Trend", "52w high", "52w low", "Drawdown",
    "vs AEX 1M", "vs AEX 3M", "vs AEX 1Y", "Signal", "Date",
)
(_NAME, _SYMBOL, _CLOSE, _CHANGE, _TREND, _HIGH, _LOW, _DRAWDOWN,
 _REL_1M, _REL_3M, _REL_1Y, _SIGNAL, _DATE) = range(13)
#: The "vs AEX" columns with the period each one shows.
_RELATIVE_COLUMNS = {_REL_1M: "1M", _REL_3M: "3M", _REL_1Y: "1Y"}
#: Index of the sparkline column.
TREND_COLUMN = _TREND
#: Index of the Golden/Death Cross column.
SIGNAL_COLUMN = _SIGNAL

#: Role that returns the raw value used for sorting.
SORT_ROLE = Qt.UserRole
#: Role that returns the recent closes (a tuple, oldest first) for the sparkline.
TREND_ROLE = Qt.UserRole + 1

_NO_PARENT = QModelIndex()


def format_change(change_pct: float | None) -> str:
    """Format a daily change so gain and loss differ by symbol and sign, not colour.

    :param change_pct: Change in percent, or ``None``.
    :returns: For example ``"▲ +1.23%"``, ``"▼ -0.50%"``, ``"■ 0.00%"`` or ``"-"``.
    """
    if change_pct is None:
        return "-"
    if round(change_pct, 2) > 0:
        return f"▲ +{change_pct:.2f}%"
    if round(change_pct, 2) < 0:
        return f"▼ {change_pct:.2f}%"
    return "■ 0.00%"


#: What the 52-week columns mean, shown when hovering over their headers.
HEADER_TIPS = {
    _HIGH: "Highest close of the last 252 trading days (about a year).",
    _LOW: "Lowest close of the last 252 trading days (about a year).",
    _DRAWDOWN: "How far the last close is below the 52-week high, in percent. "
               "0.00% means it closed at its high.",
    _REL_1M: "How much better (up arrow) or worse (down arrow) the stock did than {index} "
             "over the last month, in percent. Dash: not enough history, or this is an index.",
    _REL_3M: "How much better (up arrow) or worse (down arrow) the stock did than {index} "
             "over the last 3 months, in percent.",
    _REL_1Y: "How much better (up arrow) or worse (down arrow) the stock did than {index} "
             "over the last year, in percent.",
    _SIGNAL: "Shows a Golden Cross (up arrow) or Death Cross (down arrow) when one happened "
             "in the last 10 trading days: the faster average of the closing price moved "
             "above or below the slower one. Empty means none lately.",
}


def format_drawdown(drawdown_pct: float | None) -> str:
    """Format the distance below the 52-week high.

    :param drawdown_pct: Percent below the high (never negative), or ``None``.
    :returns: For example ``"-12.34%"``, ``"0.00%"`` (at the high) or ``"-"``.
    """
    if drawdown_pct is None:
        return "-"
    if round(drawdown_pct, 2) == 0:
        return "0.00%"
    return f"-{drawdown_pct:.2f}%"


def _period_change(trend: tuple[float, ...]) -> float | None:
    """Return the change over the whole sparkline period in percent, or ``None``."""
    if len(trend) < 2 or not trend[0]:
        return None
    return (trend[-1] / trend[0] - 1) * 100


def trend_tooltip(trend: tuple[float, ...]) -> str:
    """Describe a sparkline in words, so the direction does not depend on colour.

    :param trend: Recent closes, oldest first.
    :returns: For example ``"Last 61 closes: ▲ +4.20%"``, or a note that there is no trend.
    """
    change = _period_change(trend)
    if change is None:
        return "Not enough data for a trend"
    return f"Last {len(trend)} closes: {format_change(change)}"


class SparklineDelegate(QStyledItemDelegate):
    """Paints the recent closes of a row as a small line in its cell.

    The line is scaled to its own minimum and maximum. A green or red line is only
    a hint; the tooltip and the sort order carry the direction in words and numbers.
    """

    def paint(self, painter: QPainter, option, index: QModelIndex) -> None:
        """Draw the cell background, then the line."""
        style = option.widget.style() if option.widget else None
        if style is not None:
            style.drawPrimitive(QStyle.PE_PanelItemViewItem, option, painter, option.widget)
        trend = index.data(TREND_ROLE) or ()
        rect = option.rect.adjusted(4, 4, -4, -4)
        if len(trend) < 2 or rect.width() < 2 or rect.height() < 2:
            return
        low, high = min(trend), max(trend)
        span = (high - low) or 1.0
        step = rect.width() / (len(trend) - 1)
        points = QPolygonF([
            QPointF(
                rect.left() + i * step,
                rect.bottom() - (value - low) / span * rect.height()
                if high != low else rect.center().y(),
            )
            for i, value in enumerate(trend)
        ])
        colour = QColor(colours.GAIN if trend[-1] >= trend[0] else colours.LOSS)
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, rendering.antialiasing)
        painter.setPen(QPen(colour, 1.5))
        painter.drawPolyline(points)
        painter.restore()


class WatchlistModel(QAbstractTableModel):
    """Read-only model over a list of :class:`~aexapp.watchlist.WatchlistEntry`.

    :param entries: Initial rows.
    :param parent: Optional Qt parent.
    """

    def __init__(self, entries: list[WatchlistEntry] | None = None, parent=None) -> None:
        """Store the entries."""
        super().__init__(parent)
        self._entries = list(entries or [])

    def set_entries(self, entries: list[WatchlistEntry]) -> None:
        """Replace all rows.

        :param entries: The new rows.
        """
        self.beginResetModel()
        self._entries = list(entries)
        self.endResetModel()

    def entries(self) -> list[WatchlistEntry]:
        """Return a copy of the rows."""
        return list(self._entries)

    def rowCount(self, parent: QModelIndex = _NO_PARENT) -> int:  # noqa: N802
        """Return the number of rows."""
        return 0 if parent.isValid() else len(self._entries)

    def columnCount(self, parent: QModelIndex = _NO_PARENT) -> int:  # noqa: N802
        """Return the number of columns."""
        return 0 if parent.isValid() else len(COLUMNS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):  # noqa: N802
        """Return column titles."""
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            if section in _RELATIVE_COLUMNS:
                return f"vs {self._benchmark() or 'index'} {_RELATIVE_COLUMNS[section]}"
            return COLUMNS[section]
        if orientation == Qt.Horizontal and role == Qt.ToolTipRole:
            tip = HEADER_TIPS.get(section)
            label = self._benchmark()
            return tip and tip.replace("{index}", f"the {label}" if label else "its index")
        return None

    def _benchmark(self) -> str:
        """Return the index all stocks in the table are compared with, or ``""``.

        A table without stocks counts as the AEX's.
        """
        labels = {e.benchmark for e in self._entries if e.benchmark}
        if len(labels) > 1:
            return ""
        return labels.pop() if labels else "AEX"

    def data(self, index: QModelIndex, role=Qt.DisplayRole):
        """Return display text, sort values and alignment for a cell."""
        if not index.isValid():
            return None
        entry, col = self._entries[index.row()], index.column()
        if role == Qt.DisplayRole:
            return self._text(entry, col)
        if role == SORT_ROLE:
            return self._sort_value(entry, col)
        if role == TREND_ROLE and col == _TREND:
            return entry.trend
        if role == Qt.ToolTipRole and col == _TREND:
            return trend_tooltip(entry.trend)
        if role in (Qt.AccessibleTextRole, Qt.AccessibleDescriptionRole) and col == _TREND:
            return f"{entry.name}, trend. {trend_tooltip(entry.trend)}"
        if role == Qt.ToolTipRole and col in _RELATIVE_COLUMNS:
            label = _RELATIVE_COLUMNS[col]
            found = entry.relative.get(label)
            if found is None:
                return None
            return describe_relative(entry.name, label, found, entry.benchmark)
        if role == Qt.ToolTipRole and col == _SIGNAL and entry.crossover is not None:
            return explain_crossover(entry.name, entry.crossover, entry.crossover_age)
        if role == Qt.ToolTipRole and col == _DRAWDOWN and entry.drawdown_pct is not None:
            return (
                f"{format_drawdown(entry.drawdown_pct)} from the 52-week high of "
                f"{entry.high_52w:,.2f} (low {entry.low_52w:,.2f})"
            )
        if role == Qt.TextAlignmentRole and col in (
            _CLOSE, _CHANGE, _HIGH, _LOW, _DRAWDOWN, *_RELATIVE_COLUMNS
        ):
            return int(Qt.AlignRight | Qt.AlignVCenter)
        if role == Qt.ForegroundRole and col == _CHANGE and entry.change_pct:
            # Colour is only a hint on top of the arrow and sign.
            return QBrush(QColor(colours.GAIN if entry.change_pct > 0 else colours.LOSS))
        return None

    @staticmethod
    def _text(entry: WatchlistEntry, col: int) -> str:
        """Return the display text of a cell."""
        if col == _NAME:
            return entry.name
        if col == _SYMBOL:
            return entry.symbol
        # Prices in another currency than the euro are followed by it.
        unit = "" if entry.currency == "EUR" else f" {entry.currency}"
        if col == _CLOSE:
            return "-" if entry.last_close is None else f"{entry.last_close:,.2f}{unit}"
        if col == _CHANGE:
            return format_change(entry.change_pct)
        if col == _TREND:
            return ""
        if col == _HIGH:
            return "-" if entry.high_52w is None else f"{entry.high_52w:,.2f}{unit}"
        if col == _LOW:
            return "-" if entry.low_52w is None else f"{entry.low_52w:,.2f}{unit}"
        if col == _DRAWDOWN:
            return format_drawdown(entry.drawdown_pct)
        if col in _RELATIVE_COLUMNS:
            found = entry.relative.get(_RELATIVE_COLUMNS[col])
            return "-" if found is None else format_change(found.pct)
        if col == _SIGNAL:
            if entry.crossover is None:
                return ""
            return ("▲ " if entry.crossover.kind == GOLDEN else "▼ ") + entry.crossover.name
        return "no data" if entry.as_of is None else entry.as_of.isoformat()

    @staticmethod
    def _sort_value(entry: WatchlistEntry, col: int):
        """Return the raw value of a cell; ``None`` sorts as lowest."""
        values = (
            entry.name.lower(), entry.symbol, entry.last_close, entry.change_pct,
            _period_change(entry.trend), entry.high_52w, entry.low_52w, entry.drawdown_pct,
            *(None if (found := entry.relative.get(label)) is None else found.pct
              for label in _RELATIVE_COLUMNS.values()),
            None if entry.crossover is None else (1 if entry.crossover.kind == GOLDEN else -1),
            entry.as_of,
        )
        return values[col]


class WatchlistSortProxy(QSortFilterProxyModel):
    """Sorts by the raw value (numbers as numbers, dates as dates), empty cells last."""

    def lessThan(self, left: QModelIndex, right: QModelIndex) -> bool:  # noqa: N802
        """Compare two cells by their raw values."""
        a, b = left.data(SORT_ROLE), right.data(SORT_ROLE)
        if a is None or b is None:
            # Qt flips the result for descending order, so these keep empty cells last.
            if a is None and b is None:
                return False
            descending = self.sortOrder() == Qt.DescendingOrder
            return descending if a is None else not descending
        return a < b
