"""The top of the start page: the company logo and the ways further.

The shortlist below it is the main window's price table.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from aexapp.ui.focus_order import FOCUS_COLOUR
from aexapp.ui.logo import logo_label

#: The heading of the investor's own stocks.
SHORTLIST_LABEL = "My shortlist"
#: Height of the logo, in pixels.
LOGO_HEIGHT = 170

_BUTTON_STYLE = (
    "QPushButton {font-size: 16pt; padding: 12px; border: 2px solid #777777;"
    " border-radius: 6px; background: #f4f6fa; color: #000000;} "
    f"QPushButton:focus {{border: 3px solid {FOCUS_COLOUR}; background: #dde6f3;}} "
    # Dashed as well as grey, so that it does not rest on colour alone.
    "QPushButton:disabled {border: 2px dashed #8a8a8a; background: transparent; color: #666666;}"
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


class StartPage(QWidget):
    """The logo, a button for the indices and one for the indicator settings.

    It is kept low, so that the shortlist under it has most of the window.

    :param parent: Optional Qt parent.
    """

    #: The list of indices was asked for.
    indices_chosen = Signal()
    #: The indicator settings were asked for.
    settings_chosen = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        """Build the logo and the buttons."""
        super().__init__(parent)
        #: The crest and the company name.
        self.logo = logo_label(LOGO_HEIGHT)
        self.indices_button = big_button("Indices", 220)
        self.settings_button = QPushButton("Indicator settings...")
        self.settings_button.setToolTip("Choose which indicators the charts show.")
        press_on_enter(self.settings_button)
        self.settings_button.clicked.connect(lambda _=False: self.settings_chosen.emit())
        self.indices_button.clicked.connect(lambda _=False: self.indices_chosen.emit())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        # As high as the logo and no more: spare height goes to the shortlist.
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        # The buttons stand beside the logo, to leave the height to the shortlist.
        buttons = QVBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(self.indices_button)
        buttons.addWidget(self.settings_button)
        buttons.addStretch(1)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.logo)
        row.addSpacing(48)
        row.addLayout(buttons)
        row.addStretch(1)
        layout.addLayout(row)
