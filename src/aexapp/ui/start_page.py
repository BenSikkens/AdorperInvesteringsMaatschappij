"""The page the app opens on: the name of the app and what there is to look at."""

from __future__ import annotations

from collections.abc import Sequence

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


class StartPage(QWidget):
    """A title and one button per index, then one for the shortlist.

    :param indexes: The label of every index that can be looked at, in order.
    :param parent: Optional Qt parent.
    """

    #: The position of an index in ``indexes`` was chosen.
    index_chosen = Signal(int)
    #: The shortlist was chosen.
    shortlist_chosen = Signal()
    #: The indicator settings were asked for.
    settings_chosen = Signal()

    def __init__(self, indexes: Sequence[str], parent: QWidget | None = None) -> None:
        """Build the title and the buttons."""
        super().__init__(parent)
        title = QLabel(SHORT_NAME)
        title.setStyleSheet("font-size: 32pt; font-weight: bold;")
        name = QLabel(APP_NAME)
        name.setStyleSheet("font-size: 14pt;")
        question = QLabel("What do you want to look at?")
        #: One button per index, in the order given.
        self.index_buttons = [QPushButton(label) for label in indexes]
        self.shortlist_button = QPushButton(SHORTLIST_LABEL)
        #: Every choice, first to last (also their Tab order).
        self.buttons = [*self.index_buttons, self.shortlist_button]
        self.settings_button = QPushButton("Indicator settings...")
        self.settings_button.setToolTip("Choose which indicators the charts show.")
        self.settings_button.clicked.connect(lambda _=False: self.settings_chosen.emit())
        for position, button in enumerate(self.index_buttons):
            button.clicked.connect(
                lambda _=False, chosen=position: self.index_chosen.emit(chosen))
        self.shortlist_button.clicked.connect(lambda _=False: self.shortlist_chosen.emit())

        layout = QVBoxLayout(self)
        layout.addStretch(1)
        for widget in (title, name, question):
            widget.setAlignment(Qt.AlignHCenter)
            layout.addWidget(widget)
        for button in (*self.buttons, self.settings_button):
            if button is not self.settings_button:
                button.setStyleSheet(_BUTTON_STYLE)
            button.setMinimumWidth(320)
            layout.addWidget(button, 0, Qt.AlignHCenter)
            # Outside a dialog Enter does not press a button by itself.
            for key in (Qt.Key_Return, Qt.Key_Enter):
                shortcut = QShortcut(QKeySequence(key), button)
                shortcut.setContext(Qt.WidgetShortcut)
                shortcut.activated.connect(button.click)
        layout.addStretch(2)
