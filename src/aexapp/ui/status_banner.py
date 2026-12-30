"""A one-line banner that tells the user how fresh the data is."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QWidget

from aexapp import colours
from aexapp.refresh import RefreshResult, Status

_WARNING = f"background:{colours.WARNING_BACKGROUND}; color:{colours.WARNING_TEXT};"
_ERROR = f"background:{colours.ERROR_BACKGROUND}; color:{colours.ERROR_TEXT};"
_STYLES = {
    Status.PARTIAL: _WARNING,
    Status.CANCELLED: _WARNING,
    Status.UNAVAILABLE: _ERROR,
    Status.ERROR: _ERROR,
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

    def show_error(self, message: str) -> None:
        """Show that something failed, in the same red as an unavailable data source.

        :param message: The text to show.
        """
        self.setStyleSheet(_ERROR)
        self.setText(message)
        self.show()

    def show_warning(self, message: str) -> None:
        """Show a plain warning, in the same yellow as a partial update.

        :param message: The text to show.
        """
        self.setStyleSheet(_STYLES[Status.PARTIAL])
        self.setText(message)
        self.show()
