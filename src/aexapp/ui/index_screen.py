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
from aexapp.ui.theme import make_heading


def choice_text(label: str, stocks: int) -> str:
    """Return what an index's button says.

    :param label: The index's name, such as ``"AEX"``.
    :param stocks: How many stocks it has in the instrument list.
    :returns: For example ``"AEX (25 stocks)"``.
    """
    return f"{label} ({stocks} {'stock' if stocks == 1 else 'stocks'})"


class IndexScreen(QWidget):
    """One button per index, each with "Use" and "Download at startup" tick boxes.

    The shortlist has a "Download at startup" box of its own. The list scrolls when there are
    more indices than the window holds. The "Use" boxes are hidden until :meth:`set_unused`,
    and the download boxes until :meth:`set_skipped`, says what is ticked. An index that is
    not used cannot be opened and its download box is greyed out.

    :param indexes: ``(label, number of stocks)`` or ``(label, number of stocks, region)`` for
        every index, in order. A region is written as a heading above its first index.
    :param parent: Optional Qt parent.
    """

    #: The position of an index in ``indexes`` was chosen.
    index_chosen = Signal(int)
    #: The investor ticked or unticked a box.
    ticks_changed = Signal()
    #: The investor ticked or unticked a "Use" box.
    use_changed = Signal()

    def __init__(self, indexes: Sequence[tuple], parent: QWidget | None = None) -> None:
        """Build the buttons and boxes."""
        super().__init__(parent)
        question = QLabel("Which index do you want to look at?")
        question.setAlignment(Qt.AlignHCenter)
        make_heading(question)
        #: One button per index, in the order given.
        # "&&" shows one "&": a single one makes Qt underline the next letter instead.
        self.buttons = [big_button(choice_text(label, stocks).replace("&", "&&"))
                        for label, stocks, *_ in indexes]
        #: The "Use" box of every index, in the same order.
        self.use_boxes = [self._use_box(label) for label, *_ in indexes]
        #: The "Download at startup" box of every index, in the same order.
        self.boxes = [self._box(f"Download at startup the {label}") for label, *_ in indexes]
        self.shortlist_box = self._box("Download at startup my shortlist")
        self.shortlist_label = QLabel("My shortlist")
        self.shortlist_label.setMinimumWidth(320)
        self.shortlist_label.setAlignment(Qt.AlignHCenter)
        listed = QWidget()
        column = QVBoxLayout(listed)
        column.addStretch(1)
        #: The heading of every region, in the order shown.
        self.region_labels: list[QLabel] = []
        region = ""
        for position, button in enumerate(self.buttons):
            found = next(iter(indexes[position][2:]), "")
            if found and found != region:
                region = found
                self._add_region(column, region)
            button.clicked.connect(
                lambda _=False, chosen=position: self.index_chosen.emit(chosen))
            self._add_row(column, button, self.use_boxes[position], self.boxes[position])
        # As wide as a "Use" box, so the shortlist's download box lines up with the others.
        self._no_use_box = QWidget()
        if self.use_boxes:
            self._no_use_box.setFixedWidth(self.use_boxes[0].sizeHint().width())
        self._add_row(column, self.shortlist_label, self._no_use_box, self.shortlist_box)
        #: Says that every index is unticked.
        self.none_used = QLabel('No index is in use. Tick "Use" to open or download one.')
        self.none_used.setAlignment(Qt.AlignHCenter)
        self.none_used.setWordWrap(True)
        column.addStretch(2)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setFocusPolicy(Qt.NoFocus)    # Tab goes from button to button
        self.scroll.setWidget(listed)
        layout = QVBoxLayout(self)
        layout.addWidget(question)
        layout.addWidget(self.none_used)
        layout.addWidget(self.scroll, 1)
        for widget in (self.none_used, *self.use_boxes, self._no_use_box, *self.boxes,
                       self.shortlist_box, self.shortlist_label):
            widget.hide()

    def _add_region(self, column: QVBoxLayout, region: str) -> None:
        """Put the name of a region above its indexes.

        :param column: The list.
        :param region: What the region is called.
        """
        heading = QLabel(region)
        heading.setAlignment(Qt.AlignHCenter)
        make_heading(heading)
        self.region_labels.append(heading)
        column.addWidget(heading)

    def _use_box(self, label: str) -> QCheckBox:
        """Make the "Use" box of an index.

        :param label: The index's name, which a screen reader says with it.
        """
        box = QCheckBox("Use")
        box.setAccessibleName(f"Use the {label}")
        box.setChecked(True)
        box.toggled.connect(lambda _=False: self._use_toggled())
        return box

    def _box(self, name: str) -> QCheckBox:
        """Make a "Download at startup" box.

        :param name: What a screen reader calls it, which names what is downloaded.
        """
        box = QCheckBox("Download at startup")
        box.setAccessibleName(name)
        box.toggled.connect(lambda _=False: self.ticks_changed.emit())
        return box

    @staticmethod
    def _add_row(column: QVBoxLayout, choice: QWidget, *boxes: QWidget) -> None:
        """Put a choice and its boxes on one centred line."""
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(choice)
        for box in boxes:
            row.addWidget(box)
        row.addStretch(1)
        column.addLayout(row)

    def set_unused(self, keys: Sequence[str], unused: Collection[str]) -> None:
        """Show the "Use" boxes, unticked for the indexes that are not used.

        :param keys: The name of every index among the unused ones, in the order of the buttons.
        :param unused: The indexes that are not used.
        """
        for key, box in zip(keys, self.use_boxes, strict=True):
            box.blockSignals(True)
            box.setChecked(key not in unused)
            box.blockSignals(False)
            box.show()
        self._no_use_box.show()
        self._show_use()

    def unused(self, keys: Sequence[str]) -> set[str]:
        """Return the names of the indexes whose "Use" box is unticked.

        :param keys: As for :meth:`set_unused`.
        """
        return {key for key, box in zip(keys, self.use_boxes, strict=True)
                if not box.isChecked()}

    def _show_use(self) -> None:
        """Enable what belongs to a used index, and say when none is used."""
        for button, use, download in zip(
                self.buttons, self.use_boxes, self.boxes, strict=True):
            button.setEnabled(use.isChecked())
            download.setEnabled(use.isChecked())
        self.none_used.setVisible(
            bool(self.use_boxes) and not any(b.isChecked() for b in self.use_boxes))

    def _use_toggled(self) -> None:
        """Apply a ticked or unticked "Use" box and tell the window."""
        self._show_use()
        self.use_changed.emit()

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

    def focus_choice(self, position: int | None = None) -> None:
        """Put the keyboard focus on an index and scroll it into view.

        An index that is not used gets the focus on its "Use" box instead.

        :param position: Which index; ``None`` takes the first used one, else the first.
        """
        if not self.buttons:
            return
        if position is None:
            position = next((n for n, b in enumerate(self.buttons) if b.isEnabled()), 0)
        button = self.buttons[position]
        target = button if button.isEnabled() else self.use_boxes[position]
        target.setFocus(Qt.OtherFocusReason)
        self.scroll.ensureWidgetVisible(target)
