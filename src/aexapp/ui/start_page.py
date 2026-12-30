"""The page the app opens on: the name of the app and what there is to look at."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from aexapp.branding import APP_NAME, SHORT_NAME
from aexapp.ui.focus_order import FOCUS_COLOUR

#: The text of the choice that opens the investor's own stocks.
SHORTLIST_LABEL = "My shortlist"

_BUTTON_STYLE = (
    "QPushButton {font-size: 16pt; padding: 12px; border: 2px solid #777777;"
    " border-radius: 6px; background: #f4f6fa; color: #000000;} "
    f"QPushButton:focus {{border: 3px solid {FOCUS_COLOUR}; background: #dde6f3;}}"
)


def press_on_enter(button: QPushButton) -> None:
    """Let Enter press a focused button; outside a dialog it does not by itself.

    :param button: The button.
    """
    for key in (Qt.Key_Return, Qt.Key_Enter):
        shortcut = QShortcut(QKeySequence(key), button)
        shortcut.setContext(Qt.WidgetShortcut)
        shortcut.activated.connect(button.click)


def big_button(text: str) -> QPushButton:
    """Make one of the large choices of the start page and the index screen.

    :param text: What the button says.
    :returns: The button.
    """
    button = QPushButton(text)
    button.setStyleSheet(_BUTTON_STYLE)
    button.setMinimumWidth(320)
    press_on_enter(button)
    return button


class StartPage(QWidget):
    """A title, a button for the indices and one for the shortlist.

    :param parent: Optional Qt parent.
    """

    #: The list of indices was asked for.
    indices_chosen = Signal()
    #: The shortlist was chosen.
    shortlist_chosen = Signal()
    #: The indicator settings were asked for.
    settings_chosen = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        """Build the title and the buttons."""
        super().__init__(parent)
        title = QLabel(SHORT_NAME)
        title.setStyleSheet("font-size: 32pt; font-weight: bold;")
        name = QLabel(APP_NAME)
        name.setStyleSheet("font-size: 14pt;")
        question = QLabel("What do you want to look at?")
        self.indices_button = big_button("Indices")
        self.shortlist_button = big_button(SHORTLIST_LABEL)
        #: Every choice, first to last (also their Tab order).
        self.buttons = [self.indices_button, self.shortlist_button]
        self.settings_button = QPushButton("Indicator settings...")
        self.settings_button.setToolTip("Choose which indicators the charts show.")
        self.settings_button.setMinimumWidth(320)
        press_on_enter(self.settings_button)
        self.settings_button.clicked.connect(lambda _=False: self.settings_chosen.emit())
        self.indices_button.clicked.connect(lambda _=False: self.indices_chosen.emit())
        self.shortlist_button.clicked.connect(lambda _=False: self.shortlist_chosen.emit())

        layout = QVBoxLayout(self)
        layout.addStretch(1)
        for widget in (title, name, question):
            widget.setAlignment(Qt.AlignHCenter)
            layout.addWidget(widget)
        for button in (*self.buttons, self.settings_button):
            layout.addWidget(button, 0, Qt.AlignHCenter)
        layout.addStretch(2)
