"""The screen that lists the indices, reached from the start page."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QLabel, QScrollArea, QVBoxLayout, QWidget

from aexapp.ui.start_page import big_button


def choice_text(label: str, stocks: int) -> str:
    """Return what an index's button says.

    :param label: The index's name, such as ``"AEX"``.
    :param stocks: How many stocks it has in the instrument list.
    :returns: For example ``"AEX (25 stocks)"``.
    """
    return f"{label} ({stocks} {'stock' if stocks == 1 else 'stocks'})"


class IndexScreen(QWidget):
    """One button per index, scrolling when there are more than the window holds.

    :param indexes: ``(label, number of stocks)`` for every index, in order.
    :param parent: Optional Qt parent.
    """

    #: The position of an index in ``indexes`` was chosen.
    index_chosen = Signal(int)

    def __init__(self, indexes: Sequence[tuple[str, int]], parent: QWidget | None = None) -> None:
        """Build the buttons."""
        super().__init__(parent)
        question = QLabel("Which index do you want to look at?")
        question.setAlignment(Qt.AlignHCenter)
        #: One button per index, in the order given.
        self.buttons = [big_button(choice_text(label, stocks)) for label, stocks in indexes]
        listed = QWidget()
        column = QVBoxLayout(listed)
        column.addStretch(1)
        for position, button in enumerate(self.buttons):
            button.clicked.connect(
                lambda _=False, chosen=position: self.index_chosen.emit(chosen))
            column.addWidget(button, 0, Qt.AlignHCenter)
        column.addStretch(2)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setFocusPolicy(Qt.NoFocus)    # Tab goes from button to button
        self.scroll.setWidget(listed)
        layout = QVBoxLayout(self)
        layout.addWidget(question)
        layout.addWidget(self.scroll, 1)

    def focus_choice(self, position: int) -> None:
        """Put the keyboard focus on an index and scroll it into view.

        :param position: Which button.
        """
        if self.buttons:
            self.buttons[position].setFocus(Qt.OtherFocusReason)
            self.scroll.ensureWidgetVisible(self.buttons[position])
