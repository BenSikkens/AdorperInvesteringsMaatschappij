"""The screen that lists the indices, reached from the start page."""

from __future__ import annotations

from collections.abc import Collection, Sequence

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from aexapp.ui.start_page import big_button


def choice_text(label: str, stocks: int) -> str:
    """Return what an index's button says.

    :param label: The index's name, such as ``"AEX"``.
    :param stocks: How many stocks it has in the instrument list.
    :returns: For example ``"AEX (25 stocks)"``.
    """
    return f"{label} ({stocks} {'stock' if stocks == 1 else 'stocks'})"


class IndexScreen(QWidget):
    """One button per index, each with a "Download at startup" tick box, and the shortlist's.

    The list scrolls when there are more indices than the window holds. The tick boxes are
    hidden until :meth:`set_skipped` says what is ticked.

    :param indexes: ``(label, number of stocks)`` for every index, in order.
    :param parent: Optional Qt parent.
    """

    #: The position of an index in ``indexes`` was chosen.
    index_chosen = Signal(int)
    #: The investor ticked or unticked a box.
    ticks_changed = Signal()

    def __init__(self, indexes: Sequence[tuple[str, int]], parent: QWidget | None = None) -> None:
        """Build the buttons and boxes."""
        super().__init__(parent)
        question = QLabel("Which index do you want to look at?")
        question.setAlignment(Qt.AlignHCenter)
        #: One button per index, in the order given.
        self.buttons = [big_button(choice_text(label, stocks)) for label, stocks in indexes]
        #: The "Download at startup" box of every index, in the same order.
        self.boxes = [self._box(f"Download at startup the {label}") for label, _ in indexes]
        self.shortlist_box = self._box("Download at startup my shortlist")
        self.shortlist_label = QLabel("My shortlist")
        self.shortlist_label.setMinimumWidth(320)
        self.shortlist_label.setAlignment(Qt.AlignHCenter)
        listed = QWidget()
        column = QVBoxLayout(listed)
        column.addStretch(1)
        for position, button in enumerate(self.buttons):
            button.clicked.connect(
                lambda _=False, chosen=position: self.index_chosen.emit(chosen))
            self._add_row(column, button, self.boxes[position])
        self._add_row(column, self.shortlist_label, self.shortlist_box)
        column.addStretch(2)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setFocusPolicy(Qt.NoFocus)    # Tab goes from button to button
        self.scroll.setWidget(listed)
        layout = QVBoxLayout(self)
        layout.addWidget(question)
        layout.addWidget(self.scroll, 1)
        for widget in (*self.boxes, self.shortlist_box, self.shortlist_label):
            widget.hide()

    def _box(self, name: str) -> QCheckBox:
        """Make a "Download at startup" box.

        :param name: What a screen reader calls it, which names what is downloaded.
        """
        box = QCheckBox("Download at startup")
        box.setAccessibleName(name)
        box.toggled.connect(lambda _=False: self.ticks_changed.emit())
        return box

    @staticmethod
    def _add_row(column: QVBoxLayout, choice: QWidget, box: QCheckBox) -> None:
        """Put a choice and its box on one centred line."""
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(choice)
        row.addWidget(box)
        row.addStretch(1)
        column.addLayout(row)

    def set_skipped(self, keys: Sequence[str], skipped: Collection[str], shortlist: str) -> None:
        """Show the boxes, unticked for what is skipped.

        :param keys: The name of every index among the skipped ones, in the order of the buttons.
        :param skipped: What is not downloaded at startup.
        :param shortlist: The name of the shortlist among the skipped ones.
        """
        for key, box in zip([*keys, shortlist], [*self.boxes, self.shortlist_box], strict=True):
            box.blockSignals(True)
            box.setChecked(key not in skipped)
            box.blockSignals(False)
            box.show()
        self.shortlist_label.show()

    def skipped(self, keys: Sequence[str], shortlist: str) -> set[str]:
        """Return the names of what is unticked.

        :param keys: As for :meth:`set_skipped`.
        :param shortlist: As for :meth:`set_skipped`.
        """
        boxes = [*self.boxes, self.shortlist_box]
        return {key for key, box in zip([*keys, shortlist], boxes, strict=True)
                if not box.isChecked()}

    def focus_choice(self, position: int) -> None:
        """Put the keyboard focus on an index and scroll it into view.

        :param position: Which button.
        """
        if self.buttons:
            self.buttons[position].setFocus(Qt.OtherFocusReason)
            self.scroll.ensureWidgetVisible(self.buttons[position])
