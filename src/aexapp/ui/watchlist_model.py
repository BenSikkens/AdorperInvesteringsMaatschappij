"""Table model for the watchlist."""

from __future__ import annotations

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Qt
from PySide6.QtGui import QBrush, QColor

from aexapp.watchlist import WatchlistEntry

COLUMNS = ("Name", "Symbol", "Last close", "Change", "Date")
_NAME, _SYMBOL, _CLOSE, _CHANGE, _DATE = range(5)

#: Role that returns the raw value used for sorting.
SORT_ROLE = Qt.UserRole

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

    def rowCount(self, parent: QModelIndex = _NO_PARENT) -> int:  # noqa: N802
        """Return the number of rows."""
        return 0 if parent.isValid() else len(self._entries)

    def columnCount(self, parent: QModelIndex = _NO_PARENT) -> int:  # noqa: N802
        """Return the number of columns."""
        return 0 if parent.isValid() else len(COLUMNS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):  # noqa: N802
        """Return column titles."""
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return COLUMNS[section]
        return None

    def data(self, index: QModelIndex, role=Qt.DisplayRole):
        """Return display text, sort values and alignment for a cell."""
        if not index.isValid():
            return None
        entry, col = self._entries[index.row()], index.column()
        if role == Qt.DisplayRole:
            return self._text(entry, col)
        if role == SORT_ROLE:
            return self._sort_value(entry, col)
        if role == Qt.TextAlignmentRole and col in (_CLOSE, _CHANGE):
            return int(Qt.AlignRight | Qt.AlignVCenter)
        if role == Qt.ForegroundRole and col == _CHANGE and entry.change_pct:
            # Colour is only a hint on top of the arrow and sign.
            return QBrush(QColor("#0b6b2d" if entry.change_pct > 0 else "#a4121f"))
        return None

    @staticmethod
    def _text(entry: WatchlistEntry, col: int) -> str:
        """Return the display text of a cell."""
        if col == _NAME:
            return entry.name
        if col == _SYMBOL:
            return entry.symbol
        if col == _CLOSE:
            return "-" if entry.last_close is None else f"{entry.last_close:,.2f}"
        if col == _CHANGE:
            return format_change(entry.change_pct)
        return "no data" if entry.as_of is None else entry.as_of.isoformat()

    @staticmethod
    def _sort_value(entry: WatchlistEntry, col: int):
        """Return the raw value of a cell; ``None`` sorts as lowest."""
        values = (
            entry.name.lower(), entry.symbol, entry.last_close, entry.change_pct, entry.as_of,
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
