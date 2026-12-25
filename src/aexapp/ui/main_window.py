"""Main window: the watchlist table with a data-freshness banner."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHeaderView, QLabel, QTableView, QVBoxLayout, QWidget

from aexapp.refresh import RefreshResult
from aexapp.repository import PriceRow
from aexapp.ui.chart_window import ChartWindow
from aexapp.ui.status_banner import StatusBanner
from aexapp.ui.update_dialog import UpdateProgressDialog, UpdateTask
from aexapp.ui.watchlist_model import SORT_ROLE, WatchlistModel, WatchlistSortProxy
from aexapp.watchlist import WatchlistEntry


class MainWindow(QWidget):
    """Watchlist table, banner and "data as of" line.

    The window knows nothing about the database or the data provider: it is
    given callables that load entries and run the update.

    :param load_entries: Returns the rows to show.
    :param update_task: The update work for the progress dialog, which returns a
        :class:`~aexapp.refresh.RefreshResult`. ``None`` disables updating.
    :param load_prices: Returns the stored prices of one symbol; a double-click on a
        row opens its chart. ``None`` disables charts.
    :param parent: Optional Qt parent.
    """

    def __init__(
        self,
        load_entries: Callable[[], list[WatchlistEntry]],
        update_task: UpdateTask | None = None,
        load_prices: Callable[[str], list[PriceRow]] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        """Build the widgets (nothing is loaded yet)."""
        super().__init__(parent)
        self.setWindowTitle("AEX")
        self.resize(720, 640)
        self._load_entries = load_entries
        self._update_task = update_task
        self._load_prices = load_prices
        self._dialog: UpdateProgressDialog | None = None
        #: Open chart windows (kept so they are not garbage-collected).
        self.charts: list[ChartWindow] = []

        self.banner = StatusBanner()
        self.as_of_label = QLabel()
        self.model = WatchlistModel()
        self.proxy = WatchlistSortProxy()
        self.proxy.setSourceModel(self.model)
        self.proxy.setSortRole(SORT_ROLE)
        self.table = QTableView()
        self.table.setModel(self.proxy)
        self.table.setSortingEnabled(True)
        self.table.setSelectionBehavior(QTableView.SelectRows)
        self.table.setEditTriggers(QTableView.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.doubleClicked.connect(self._open_chart)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)

        layout = QVBoxLayout(self)
        layout.addWidget(self.banner)
        layout.addWidget(self.table)
        layout.addWidget(self.as_of_label)

    def reload(self) -> None:
        """Re-read the stored data and show it."""
        entries = self._load_entries()
        self.model.set_entries(entries)
        if not entries or all(e.as_of is None for e in entries):
            self.as_of_label.setText("No data stored yet.")
            return
        latest = max(e.as_of for e in entries if e.as_of)
        self.as_of_label.setText(f"Data as of {latest.isoformat()} (end-of-day closes)")

    def start(self) -> None:
        """Show stored data immediately, then update in the background."""
        self.reload()
        if self._update_task is None:
            return
        self._dialog = UpdateProgressDialog(self._update_task, self)
        self._dialog.finished_update.connect(self._on_update_finished)
        self._dialog.start()

    def _on_update_finished(self) -> None:
        """Reload and show the outcome once the update has ended."""
        dialog = self._dialog
        if dialog is not None and isinstance(dialog.report, RefreshResult):
            self.banner.show_result(dialog.report)
        elif dialog is not None and dialog.error:
            self.banner.setStyleSheet("background:#fde7e9; color:#6b0f1a;")
            self.banner.setText(
                "The update failed unexpectedly. Showing stored data. "
                "Details are in the log file."
            )
            self.banner.show()
        self.reload()

    def _open_chart(self, index) -> None:
        """Open the chart of the double-clicked row."""
        if self._load_prices is None:
            return
        symbol = self.proxy.index(index.row(), 1).data()
        name = self.proxy.index(index.row(), 0).data()
        chart = ChartWindow(symbol, name, self._load_prices(symbol))
        chart.setAttribute(Qt.WA_DeleteOnClose)
        chart.destroyed.connect(lambda _=None, c=chart: self.charts.remove(c)
                                if c in self.charts else None)
        self.charts.append(chart)
        chart.show()
