"""The table of prices, as the main window's shortlist and every index window show it."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QHeaderView, QTableView, QWidget

from aexapp.chartdata import REFERENCE_SYMBOL
from aexapp.ui.focus_order import focus_frame_style
from aexapp.ui.theme import TABLE_STYLE
from aexapp.ui.watchlist_model import (
    SIGNAL_COLUMN,
    SORT_ROLE,
    TREND_COLUMN,
    SparklineDelegate,
    WatchlistModel,
    WatchlistSortProxy,
)
from aexapp.watchlist import WatchlistEntry


class PriceTable(QTableView):
    """A sortable table of :class:`~aexapp.watchlist.WatchlistEntry` rows.

    :param parent: Optional Qt parent.
    """

    #: A row was opened by a double-click or Enter; carries its entry.
    opened = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        """Build the empty table."""
        super().__init__(parent)
        self.entries_model = WatchlistModel()
        self.proxy = WatchlistSortProxy()
        self.proxy.setSourceModel(self.entries_model)
        self.proxy.setSortRole(SORT_ROLE)
        self.setAccessibleName("Watchlist")
        self.setModel(self.proxy)
        # No column sorted at first: the index comes first, then the stocks by name.
        self.horizontalHeader().setSortIndicator(-1, Qt.AscendingOrder)
        self.setSortingEnabled(True)
        self.setSelectionBehavior(QTableView.SelectRows)
        self.setSelectionMode(QTableView.ExtendedSelection)
        self.setEditTriggers(QTableView.NoEditTriggers)
        self.verticalHeader().hide()
        self.setItemDelegateForColumn(TREND_COLUMN, SparklineDelegate(self))
        # 13 columns: a narrower default keeps the name column from being squeezed out.
        self.horizontalHeader().setDefaultSectionSize(92)
        self.setColumnWidth(TREND_COLUMN, 110)
        self.setColumnWidth(SIGNAL_COLUMN, 125)
        self.setStyleSheet(TABLE_STYLE + focus_frame_style("QTableView"))
        # Tab must leave the table (arrows move between cells), or a keyboard user is trapped.
        self.setTabKeyNavigation(False)
        self.doubleClicked.connect(self._open)
        # Enter opens the current row too, so the keyboard is enough. A shortcut (not
        # "activated") so a single-click desktop setting cannot open charts by accident.
        for key in (Qt.Key_Return, Qt.Key_Enter):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.setContext(Qt.WidgetShortcut)
            shortcut.activated.connect(lambda: self._open(self.currentIndex()))
        self.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)

    def _open(self, index) -> None:
        """Tell which row was opened."""
        if index.isValid():
            self.opened.emit(
                self.entries_model.entries()[self.proxy.mapToSource(index).row()])

    def shown_entries(self) -> list[WatchlistEntry]:
        """Return the rows, top to bottom."""
        entries = self.entries_model.entries()
        return [entries[self.proxy.mapToSource(self.proxy.index(r, 0)).row()]
                for r in range(self.proxy.rowCount())]

    def selected_symbols(self) -> list[str]:
        """Return the symbols of the selected rows, in table order."""
        # Not selectedRows(): with hidden columns (the start page) Qt selects only the
        # visible cells, and does not count that as a whole row.
        rows = sorted({i.row() for i in self.selectionModel().selectedIndexes()})
        return [self.proxy.index(r, 1).data() for r in rows]

    def reference(self) -> tuple[str, str]:
        """Return the ticker and name of the index the selected rows are compared with.

        That is the index of the selected stocks when they share one, and otherwise the
        AEX.
        """
        selected = set(self.selected_symbols())
        found = {(e.benchmark_symbol, e.benchmark) for e in self.entries_model.entries()
                 if e.symbol in selected and e.benchmark_symbol}
        return found.pop() if len(found) == 1 else (REFERENCE_SYMBOL, "AEX")

    def comparable(self) -> bool:
        """Whether something besides the reference is selected."""
        reference, _ = self.reference()
        return any(s != reference for s in self.selected_symbols())
