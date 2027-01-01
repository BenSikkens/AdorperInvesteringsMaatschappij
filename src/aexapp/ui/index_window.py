"""The window of one index: the index and all its stocks.

The main window opens these, several side by side, and does what they ask for (charts,
comparisons, exports and downloads), so that every window shares the same charts, choices
and download.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCloseEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from aexapp.staleness import staleness_message
from aexapp.ui.focus_order import set_tab_order
from aexapp.ui.price_table import PriceTable
from aexapp.ui.status_banner import StatusBanner
from aexapp.ui.theme import make_heading


class IndexWindow(QWidget):
    """The overview of one index in a window of its own.

    :param host: The main window.
    :param position: Which of the main window's indexes this shows.
    """

    #: The window was closed; carries itself.
    closed = Signal(object)

    def __init__(self, host, position: int) -> None:
        """Build the widgets and show the stored prices."""
        super().__init__(host, Qt.Window)
        self.host, self.position = host, position
        self.overview = host.overview(position)
        label = self.overview.label
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle(label)
        self.resize(1250, 640)
        self.banner = StatusBanner()
        self.heading = QLabel(label)
        make_heading(self.heading)
        # Above the table when instruments have no prices.
        self.missing_row = QWidget()
        self.missing_label = QLabel()
        self.missing_label.setWordWrap(True)
        self.download_button = QPushButton("Download")
        self.download_button.setAccessibleName(f"Download the prices of the {label}")
        self.download_button.clicked.connect(lambda _=False: self.update_now())
        missing = QHBoxLayout(self.missing_row)
        missing.setContentsMargins(0, 0, 0, 0)
        missing.addWidget(self.missing_label, 1)
        missing.addWidget(self.download_button)
        self.table = PriceTable()
        self.table.setAccessibleName(label)
        self.table.opened.connect(lambda entry: host.open_chart(entry, self))
        self.table.selectionModel().selectionChanged.connect(self._update_compare_button)
        self.as_of_label = QLabel()
        self.compare_button = QPushButton("Compare selected")
        self.compare_button.setToolTip(
            "Select one or more stocks (Ctrl-click or Shift-click) to compare them "
            "with their index, rebased to 100.")
        self.compare_button.setEnabled(False)
        self.compare_button.clicked.connect(
            lambda _=False: host.open_compare(self.table, self))
        self.update_button = QPushButton("Update now")
        self.update_button.setToolTip(f"Download the prices of the {label} that are missing.")
        self.update_button.setVisible(host.can_update)
        self.update_button.clicked.connect(lambda _=False: self.update_now())
        self.export_button = QPushButton("Export CSV...")
        self.export_button.setToolTip(
            "Save the stored prices of all instruments, or of the selected rows, "
            "as a CSV file for a spreadsheet.")
        self.export_button.setVisible(host.can_export)
        self.export_button.clicked.connect(
            lambda _=False: host.export_rows(
                self.table.selected_symbols(), self, self._say_export))
        self.export_note = QLabel()
        self.export_note.setWordWrap(True)
        self.export_note.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.export_note.hide()

        layout = QVBoxLayout(self)
        layout.addWidget(self.banner)
        layout.addWidget(self.heading)
        layout.addWidget(self.missing_row)
        layout.addWidget(self.table, 1)
        bottom = QHBoxLayout()
        bottom.addWidget(self.as_of_label, 1)
        for button in (self.compare_button, self.update_button, self.export_button):
            bottom.addWidget(button)
        layout.addLayout(bottom)
        layout.addWidget(self.export_note)
        for keys in (QKeySequence(Qt.Key_Escape), QKeySequence(QKeySequence.Back)):
            QShortcut(keys, self).activated.connect(self.close)
        set_tab_order([self.download_button, self.table, self.compare_button,
                       self.update_button, self.export_button])
        self.reload()
        self.table.setFocus(Qt.OtherFocusReason)

    def update_now(self) -> None:
        """Download the prices of this index, or say why not now."""
        self.host.run_update(symbols=list(self.overview.symbols) or None, over=self)

    def reload(self) -> None:
        """Re-read the stored prices of the index and show them."""
        entries = self.overview.load()
        self.table.entries_model.set_entries(entries)
        latest = max((e.as_of for e in entries if e.as_of), default=None)
        self.latest = latest
        self.as_of_label.setText(
            f"Data as of {latest.isoformat()} (end-of-day closes)" if latest
            else "No data stored yet.")
        missing = sum(1 for e in entries if e.as_of is None)
        self.missing_row.setVisible(self.host.can_update and missing > 0)
        if missing == len(entries):
            self.missing_label.setText(
                f"No prices are stored for the {self.overview.label} yet.")
        else:
            self.missing_label.setText(
                f"No prices are stored yet for {missing} of the {len(entries)} "
                f"instruments of the {self.overview.label}.")
        self._update_compare_button()

    def show_staleness(self) -> None:
        """Warn if the newest price is old, unless the banner says something else."""
        if not self.banner.isHidden():
            return
        message = staleness_message(self.latest, self.host.today(), self.host.stale_after_days())
        if message is not None:
            self.banner.show_warning(message)

    def _update_compare_button(self) -> None:
        """Enable "Compare selected" when there is something to compare."""
        self.compare_button.setEnabled(self.host.can_chart and self.table.comparable())

    def _say_export(self, text: str) -> None:
        """Show the outcome of an export under the table."""
        self.export_note.setText(text)
        self.export_note.show()

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt's name
        """Tell the main window."""
        super().closeEvent(event)
        if event.isAccepted():
            self.hide()    # first, so that the main window can take the focus
            self.closed.emit(self)
