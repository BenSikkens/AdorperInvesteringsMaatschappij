"""The "Markets" panel of the start page: one row for every index in use."""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QHeaderView, QLabel, QTableView, QVBoxLayout, QWidget

from aexapp.ui.focus_order import focus_frame_style
from aexapp.ui.theme import TABLE_STYLE, make_heading
from aexapp.ui.watchlist_model import COLUMNS, TREND_COLUMN, SparklineDelegate, WatchlistModel
from aexapp.watchlist import WatchlistEntry

#: The columns shown, out of the watchlist's.
MARKET_COLUMNS = ("Name", "Last close", "Change", "Trend")
#: What stands in place of the last close of an index without stored prices.
NO_PRICES = "no prices"


class MarketsModel(WatchlistModel):
    """The watchlist's model, saying in words when an index has no prices."""

    def data(self, index, role=Qt.DisplayRole):
        """Return a cell, with :data:`NO_PRICES` and the date of the close added."""
        if index.isValid():
            entry = self.entries()[index.row()]
            if (role == Qt.DisplayRole and entry.last_close is None
                    and COLUMNS[index.column()] == "Last close"):
                return NO_PRICES
            if role == Qt.ToolTipRole and index.column() == 0:
                if entry.as_of is None:
                    return f"No prices are stored for the {entry.name} yet."
                return f"Close of {entry.as_of.isoformat()}. Press Enter to open the index."
        return super().data(index, role)


class MarketsPanel(QWidget):
    """A heading and a table of the indices, opened by Enter or a double-click.

    :param parent: Optional Qt parent.
    """

    #: A row was opened; carries its number.
    opened = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        """Build the empty table."""
        super().__init__(parent)
        heading = QLabel("Markets")
        make_heading(heading)
        #: Says that no index is in use.
        self.note = QLabel('No index is in use. Press "Indices" to tick one.')
        self.note.setWordWrap(True)
        self.note.hide()
        self.model = MarketsModel()
        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QTableView.SelectRows)
        self.table.setSelectionMode(QTableView.SingleSelection)
        self.table.setEditTriggers(QTableView.NoEditTriggers)
        self.table.setTabKeyNavigation(False)    # Tab leaves the table
        self.table.verticalHeader().hide()
        self.table.setStyleSheet(TABLE_STYLE + focus_frame_style("QTableView"))
        self.table.setAccessibleName("Markets")
        self.table.setItemDelegateForColumn(TREND_COLUMN, SparklineDelegate(self.table))
        header = self.table.horizontalHeader()
        header.setHighlightSections(False)
        for column, title in enumerate(COLUMNS):
            self.table.setColumnHidden(column, title not in MARKET_COLUMNS)
            if title in ("Last close", "Change"):
                header.setSectionResizeMode(column, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.resizeSection(TREND_COLUMN, 110)
        self.table.doubleClicked.connect(lambda index: self.opened.emit(index.row()))
        for key in (Qt.Key_Return, Qt.Key_Enter):
            shortcut = QShortcut(QKeySequence(key), self.table)
            shortcut.setContext(Qt.WidgetShortcut)
            shortcut.activated.connect(self._open_current)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(heading)
        layout.addWidget(self.note)
        layout.addWidget(self.table, 1)

    def show_markets(self, labels: list[str], entries: list[WatchlistEntry]) -> None:
        """Fill the table, keeping the chosen row.

        :param labels: What each index is called.
        :param entries: The rows of the indices, in the same order.
        """
        row = self.table.currentIndex().row()
        self.model.set_entries(
            [replace(entry, name=label) for label, entry in zip(labels, entries, strict=True)])
        self.note.setVisible(not entries)
        if entries:
            self.select(max(0, min(row, len(entries) - 1)))

    def select(self, row: int) -> None:
        """Make a row the current one and scroll it into view.

        :param row: Which row.
        """
        self.table.setCurrentIndex(self.model.index(row, 0))
        self.table.scrollTo(self.model.index(row, 0))

    def _open_current(self) -> None:
        """Open the current row."""
        if self.table.currentIndex().isValid():
            self.opened.emit(self.table.currentIndex().row())
