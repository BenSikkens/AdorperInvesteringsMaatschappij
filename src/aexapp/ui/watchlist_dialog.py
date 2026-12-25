"""Dialog for choosing which instruments are on the watchlist."""

from __future__ import annotations

from collections.abc import Collection

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class WatchlistDialog(QDialog):
    """A checklist of all instruments.

    :param choices: ``(symbol, name)`` for every instrument, in display order.
    :param selected: Symbols that start checked; ``None`` checks everything.
    :param parent: Optional Qt parent.
    """

    def __init__(
        self,
        choices: list[tuple[str, str]],
        selected: Collection[str] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        """Build the checklist."""
        super().__init__(parent)
        self.setWindowTitle("Edit watchlist")
        self.resize(360, 560)
        self.list = QListWidget()
        for symbol, name in choices:
            item = QListWidgetItem(f"{name}  ({symbol})")
            item.setData(Qt.UserRole, symbol)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            checked = selected is None or symbol in selected
            item.setCheckState(Qt.Checked if checked else Qt.Unchecked)
            self.list.addItem(item)

        all_button = QPushButton("Select all")
        none_button = QPushButton("Select none")
        all_button.clicked.connect(lambda: self._set_all(Qt.Checked))
        none_button.clicked.connect(lambda: self._set_all(Qt.Unchecked))
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        row = QHBoxLayout()
        row.addWidget(all_button)
        row.addWidget(none_button)
        row.addStretch(1)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Tick the instruments to show in the watchlist."))
        layout.addLayout(row)
        layout.addWidget(self.list)
        layout.addWidget(buttons)

    def _set_all(self, state: Qt.CheckState) -> None:
        """Check or uncheck every item."""
        for i in range(self.list.count()):
            self.list.item(i).setCheckState(state)

    def selected_symbols(self) -> list[str]:
        """Return the checked symbols in list order.

        :returns: The chosen tickers.
        """
        return [
            self.list.item(i).data(Qt.UserRole)
            for i in range(self.list.count())
            if self.list.item(i).checkState() == Qt.Checked
        ]
