"""The start page: a header with the logo and the ways further, and the markets under it.

The shortlist beside the markets is the main window's price table, in a folding panel.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from aexapp import colours
from aexapp.ui.logo import logo_label
from aexapp.ui.markets_panel import MarketsPanel

#: The heading of the investor's own stocks.
SHORTLIST_LABEL = "My shortlist"
#: Height of the logo in the header, in pixels.
LOGO_HEIGHT = 120

_BUTTON_STYLE = (
    f"QPushButton {{font-size: 16pt; padding: 12px; border: 2px solid {colours.BORDER};"
    f" border-radius: 6px; background: {colours.BUTTON}; color: {colours.TEXT};}} "
    f"QPushButton:focus {{border: 3px solid {colours.FOCUS}; background: {colours.FOCUS_FILL};}} "
    # Dashed as well as grey, so that it does not rest on colour alone.
    f"QPushButton:disabled {{border: 2px dashed {colours.BORDER}; background: transparent;"
    f" color: {colours.DISABLED_TEXT};}}"
)


def press_on_enter(button: QPushButton) -> None:
    """Let Enter press a focused button; outside a dialog it does not by itself.

    :param button: The button.
    """
    for key in (Qt.Key_Return, Qt.Key_Enter):
        shortcut = QShortcut(QKeySequence(key), button)
        shortcut.setContext(Qt.WidgetShortcut)
        shortcut.activated.connect(button.click)


def big_button(text: str, width: int = 320) -> QPushButton:
    """Make one of the large choices of the start page and the index screen.

    :param text: What the button says.
    :param width: Least width in pixels.
    :returns: The button.
    """
    button = QPushButton(text)
    button.setStyleSheet(_BUTTON_STYLE)
    button.setMinimumWidth(width)
    press_on_enter(button)
    return button


def header_button(text: str) -> QPushButton:
    """Make one of the buttons in the header of the start page.

    :param text: What the button says.
    :returns: The button.
    """
    return big_button(text, 160)


class StartPage(QWidget):
    """The markets panel, with a header that the window puts above it.

    The header holds the logo and the buttons for the indices and the settings; it spans the
    window, over both the markets and the shortlist.

    :param parent: Optional Qt parent.
    """

    #: The list of indices was asked for.
    indices_chosen = Signal()
    #: The settings were asked for.
    settings_chosen = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        """Build the header and the markets panel."""
        super().__init__(parent)
        #: The crest and the company name.
        self.logo = logo_label(LOGO_HEIGHT)
        self.indices_button = header_button("Indices")
        self.settings_button = header_button("Settings")
        self.settings_button.setToolTip("Linked charts, software rendering and indicators.")
        self.settings_button.clicked.connect(lambda _=False: self.settings_chosen.emit())
        self.indices_button.clicked.connect(lambda _=False: self.indices_chosen.emit())
        #: The logo and the buttons.
        self.header = QWidget()
        top = QHBoxLayout(self.header)
        top.setContentsMargins(0, 0, 0, 0)
        top.addWidget(self.logo, 0, Qt.AlignLeft)
        top.addStretch(1)
        for button in (self.indices_button, self.settings_button):
            top.addWidget(button, 0, Qt.AlignVCenter)
        #: The indices in use.
        self.markets = MarketsPanel()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.markets)
