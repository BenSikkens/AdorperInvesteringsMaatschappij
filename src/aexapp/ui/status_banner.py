"""A one-line banner that tells the user how fresh the data is."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QWidget

from aexapp.refresh import RefreshResult, Status

_STYLES = {
    Status.PARTIAL: "background:#fff4ce; color:#5c4400;",
    Status.CANCELLED: "background:#fff4ce; color:#5c4400;",
    Status.UNAVAILABLE: "background:#fde7e9; color:#6b0f1a;",
    Status.ERROR: "background:#fde7e9; color:#6b0f1a;",
}


class StatusBanner(QLabel):
    """Shows the message of a :class:`~aexapp.refresh.RefreshResult`.

    Hidden when everything is up to date, visible with the message otherwise.
    The text starts with an explicit word ("Data source unavailable", ...), so
    the state is never conveyed by colour alone.

    :param parent: Optional Qt parent.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        """Create the banner, hidden."""
        super().__init__(parent)
        self.setWordWrap(True)
        self.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.setContentsMargins(8, 4, 8, 4)
        self.hide()

    def show_result(self, result: RefreshResult) -> None:
        """Update the banner for a refresh outcome.

        :param result: The outcome to show.
        """
        if result.ok:
            self.hide()
            self.setText("")
            return
        self.setStyleSheet(_STYLES[result.status])
        self.setText(result.message)
        self.show()

    def show_warning(self, message: str) -> None:
        """Show a plain warning, in the same yellow as a partial update.

        :param message: The text to show.
        """
        self.setStyleSheet(_STYLES[Status.PARTIAL])
        self.setText(message)
        self.show()
