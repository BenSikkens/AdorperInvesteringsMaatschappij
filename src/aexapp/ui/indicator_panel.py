"""The calm list of indicators beside a chart: headings, one row each, help at the bottom."""

from __future__ import annotations

from textwrap import fill

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QStyle,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from aexapp import colours
from aexapp.ui.focus_order import focus_frame_style
from aexapp.ui.theme import make_heading

#: The headings of the three groups, top to bottom.
PRICE_HEADING = "On the price chart"
PANEL_HEADING = "Below the chart"
CUSTOM_HEADING = "My own indicators"

#: A name of your own longer than this many characters goes on more than one line.
NAME_WIDTH = 22

#: Words that act like links: no box until the focus arrives.
_QUIET_STYLE = (
    "QPushButton {border: 2px solid transparent; background: transparent;"
    " text-align: left; padding: 2px 4px;} "
    f"QPushButton:hover {{text-decoration: underline; color: {colours.LINK};}} "
)


def settings_button(of: str) -> QToolButton:
    """Make the small button that opens the numbers of one indicator.

    :param of: The indicator, for the name a screen reader reads.
    """
    button = QToolButton()
    button.setText("⚙")
    button.setAutoRaise(True)
    button.setFocusPolicy(Qt.StrongFocus)
    button.setStyleSheet("QToolButton {padding: 0px 3px;} " + focus_frame_style("QToolButton"))
    button.setAccessibleName(f"Settings of {of}")
    return button


def quiet_button(text: str) -> QPushButton:
    """Make one of the buttons at the bottom of the panel.

    :param text: What it says.
    """
    button = QPushButton(text)
    button.setStyleSheet(_QUIET_STYLE + focus_frame_style("QPushButton"))
    return button


def own_name(name: str) -> str:
    """Word the name of your own indicator for its tick box, on more lines if it is long.

    :param name: The name.
    :returns: The text, with ``&`` doubled so that Qt shows it.
    """
    return fill(name, NAME_WIDTH).replace("&", "&&")


class IndicatorPanel(QWidget):
    """Three headed groups of rows and, apart from them, the buttons for help and settings.

    :param parent: Optional Qt parent.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        """Build the empty groups."""
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 8)
        layout.setSpacing(0)
        #: The group and its rows, by heading.
        self.groups: dict[str, tuple[QWidget, QVBoxLayout]] = {}
        for heading in (PRICE_HEADING, PANEL_HEADING, CUSTOM_HEADING):
            group = QWidget()
            column = QVBoxLayout(group)
            column.setContentsMargins(0, 0, 0, 10)
            column.setSpacing(0)
            title = QLabel(heading)
            make_heading(title)
            column.addWidget(title)
            layout.addWidget(group)
            self.groups[heading] = (group, column)
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet(f"color: {colours.BORDER};")
        layout.addWidget(line)
        self._footer = QVBoxLayout()
        self._footer.setSpacing(0)
        layout.addLayout(self._footer)
        layout.addStretch(1)
        self._row_height = settings_button("").sizeHint().height()

    def add_row(self, heading: str, main: QWidget, button: QWidget | None = None) -> QWidget:
        """Add one indicator to a group.

        :param heading: One of the three headings.
        :param main: Its tick box, or a label for one that is always shown.
        :param button: Its settings button, put at the right edge.
        :returns: The row, to show or hide as a whole.
        """
        row = QWidget()
        row.setMinimumHeight(self._row_height)
        box = QHBoxLayout(row)
        box.setContentsMargins(0, 0, 0, 0)
        if not isinstance(main, QCheckBox):
            # Line its name up with the names behind the tick boxes.
            style = self.style()
            main.setContentsMargins(style.pixelMetric(QStyle.PM_IndicatorWidth)
                                    + style.pixelMetric(QStyle.PM_CheckBoxLabelSpacing), 0, 0, 0)
        box.addWidget(main)
        box.addStretch(1)
        if button is not None:
            box.addWidget(button)
        self.groups[heading][1].addWidget(row)
        return row

    def add_footer(self, *buttons: QPushButton) -> None:
        """Put buttons at the bottom of the panel, one under another.

        :param buttons: From top to bottom.
        """
        for button in buttons:
            self._footer.addWidget(button)


class NumberDialog(QDialog):
    """One number of an indicator; a change applies at once.

    :param title: The window title.
    :param label: What the number is.
    :param box: The number field, which the chart keeps up to date and listens to.
    :param parent: The window the dialog belongs to.
    """

    def __init__(self, title: str, label: str, box: QWidget,
                 parent: QWidget | None = None) -> None:
        """Lay out the field and a Close button."""
        super().__init__(parent)
        self.setWindowTitle(title)
        form = QFormLayout(self)
        form.addRow(label, box)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.accept)
        form.addRow(buttons)


class PanelScroll(QScrollArea):
    """Scroll a panel up and down, and never make it narrower than its words.

    :param widget: The panel.
    :param parent: Optional Qt parent.
    """

    def __init__(self, widget: QWidget, parent: QWidget | None = None) -> None:
        """Hold the panel without a frame."""
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        # Tab goes to the controls inside; the area follows the one that has the focus.
        self.setFocusPolicy(Qt.NoFocus)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setWidget(widget)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt name
        """Return the width the panel needs, with room for the scroll bar."""
        hint = super().minimumSizeHint()
        width = (self.widget().minimumSizeHint().width()
                 + self.verticalScrollBar().sizeHint().width())
        return QSize(max(hint.width(), width), hint.height())

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt name
        """Ask for no more width than that."""
        return QSize(self.minimumSizeHint().width(), super().sizeHint().height())
