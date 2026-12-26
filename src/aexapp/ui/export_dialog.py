"""Dialog that asks which prices to export."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)


class ExportDialog(QDialog):
    """Choose between all instruments and the rows selected in the table.

    :param selected: Symbols selected in the watchlist; the second choice is only
        offered (enabled) when there are some.
    :param parent: Optional Qt parent.
    """

    def __init__(self, selected: list[str], parent: QWidget | None = None) -> None:
        """Build the two choices and the buttons."""
        super().__init__(parent)
        self.setWindowTitle("Export prices to CSV")
        self._selected = list(selected)
        self.all_button = QRadioButton("All instruments")
        self.selected_button = QRadioButton(
            f"Only the selected rows ({len(selected)})" if selected
            else "Only the selected rows (select rows in the table first)"
        )
        self.selected_button.setEnabled(bool(selected))
        self.all_button.setChecked(True)
        note = QLabel(
            "Saves the stored daily prices as a CSV file: semicolon between cells, "
            "decimal comma, dates as YYYY-MM-DD. It opens in Excel or LibreOffice."
        )
        note.setWordWrap(True)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Choose file...")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(note)
        layout.addWidget(self.all_button)
        layout.addWidget(self.selected_button)
        layout.addWidget(buttons)

    def symbols(self) -> list[str] | None:
        """Return the chosen symbols, or ``None`` for every instrument."""
        return self._selected if self.selected_button.isChecked() else None
