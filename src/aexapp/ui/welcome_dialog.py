"""Welcome screen shown on the first start, when no prices are stored yet."""

from __future__ import annotations

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QVBoxLayout, QWidget

from aexapp.branding import APP_NAME, SHORT_NAME
from aexapp.ui.logo import logo_label
from aexapp.ui.theme import HEADING_CSS, load_fonts

#: What the app does and what happens next, in plain language.
WELCOME_TEXT = (
    f'<h2 style="{HEADING_CSS}">Welcome to {SHORT_NAME}</h2>'
    f"<p>{SHORT_NAME}, the app of the {APP_NAME}, stores the daily "
    "closing prices of stock indexes, such as the AEX and DAX, and of their stocks on this "
    "computer, and "
    "shows them as charts: candlesticks with volume, comparisons with the index and "
    "technical "
    "indicators.</p>"
    "<p>There is no data yet. The app now downloads the full price history of what is "
    'ticked under "Indices" (the AEX and DAX, unless you changed that) from Yahoo Finance. '
    "This needs an internet connection and takes a few minutes.</p>"
    "<p>You can stop the download at any time. What has been downloaded is kept, "
    'and the rest follows the next time you start the app or press "Update now". '
    "After that, only the missing days are downloaded each time the app starts, "
    "and the app keeps working without a connection.</p>"
    "<p>The prices are meant for your own use.</p>"
)


class WelcomeDialog(QDialog):
    """Explain the app and offer to download the history.

    Accepted means "download now"; rejected means "not now".

    :param parent: Optional Qt parent.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        """Build the text and the two buttons."""
        super().__init__(parent)
        load_fonts()
        self.setWindowTitle("Welcome")
        self.setMinimumWidth(420)
        self.text = QLabel(WELCOME_TEXT)
        self.text.setWordWrap(True)
        buttons = QDialogButtonBox()
        self.download_button = buttons.addButton(
            "Download history", QDialogButtonBox.AcceptRole
        )
        self.later_button = buttons.addButton("Not now", QDialogButtonBox.RejectRole)
        self.download_button.setDefault(True)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        self.logo = logo_label(110)
        layout.addWidget(self.logo)
        layout.addWidget(self.text)
        layout.addWidget(buttons)
