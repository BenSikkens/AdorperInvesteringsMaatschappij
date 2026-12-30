"""A panel at the right of the window that folds away sideways to a narrow strip."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPointF, QSize, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QPainter, QPaintEvent, QPolygonF
from PySide6.QtWidgets import (
    QHBoxLayout,
    QPushButton,
    QSizePolicy,
    QStyle,
    QStyleOptionButton,
    QStylePainter,
    QWidget,
)

from aexapp import colours
from aexapp.ui.start_page import press_on_enter

#: How long folding takes, in milliseconds.
FOLD_MS = 180
#: Qt's "no maximum width".
_NO_MAXIMUM = 16777215
_STYLE = (
    f"QPushButton {{border: 1px solid {colours.BORDER}; border-radius: 4px;"
    f" background: {colours.BUTTON}; color: {colours.TEXT};}} "
    f"QPushButton:focus {{border: 3px solid {colours.FOCUS}; background: {colours.FOCUS_FILL};}}"
)


class FoldHandle(QPushButton):
    """The strip that folds the panel, with an arrow showing which way it goes.

    Folded, it also names what is behind it, read upwards.

    :param title: What the panel holds.
    :param parent: Optional Qt parent.
    """

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        """Build the unfolded strip."""
        super().__init__(parent)
        self.title = title
        #: The words drawn on the strip: the title when folded, else none.
        self.words = ""
        #: Which way the arrow points: ``True`` to the left, to unfold.
        self.points_left = False
        self.setStyleSheet(_STYLE)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)
        press_on_enter(self)
        self.show_folded(False)

    def show_folded(self, folded: bool) -> None:
        """Change the words, the tooltip and what a screen reader says.

        :param folded: Whether the panel is folded away.
        """
        self.words = self.title if folded else ""
        self.points_left = folded
        action = "Show" if folded else "Fold away"
        self.setAccessibleName(f"{action} {self.title[0].lower()}{self.title[1:]}")
        self.setToolTip(f"{action} {self.title[0].lower()}{self.title[1:]}")
        self.updateGeometry()
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt's name
        """Return a narrow strip, as wide as a line of text is high."""
        metrics = self.fontMetrics()
        return QSize(metrics.height() + 12, metrics.horizontalAdvance(self.words) + 56)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt's name
        """Keep the words whole."""
        return self.sizeHint()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Draw the button, its arrow and, when folded, its words turned a quarter."""
        painter = QStylePainter(self)
        option = QStyleOptionButton()
        self.initStyleOption(option)
        option.text = ""
        painter.drawControl(QStyle.CE_PushButton, option)
        middle = QPointF(self.width() / 2, self.height() / 2)
        # Upright in the middle; folded, above the words.
        if self.words:
            middle.setY(middle.y() - self.fontMetrics().horizontalAdvance(self.words) / 2 - 12)
        tip = -5 if self.points_left else 5
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(self.palette().buttonText())
        painter.drawPolygon(QPolygonF([
            middle + QPointF(tip, 0), middle + QPointF(-tip, -8), middle + QPointF(-tip, 8)]))
        if self.words:
            painter.setPen(self.palette().buttonText().color())
            painter.translate(0, self.height())
            painter.rotate(-90)
            painter.drawText(0, 0, self.height(), self.width(), Qt.AlignCenter, self.words)


class SidePanel(QWidget):
    """Content that is either docked at the right, with a fold handle, or fills the width.

    :param content: What the panel holds.
    :param title: What the content is, for the folded strip.
    :param parent: Optional Qt parent.
    """

    #: The investor folded (``True``) or unfolded the panel.
    fold_changed = Signal(bool)

    def __init__(self, content: QWidget, title: str, parent: QWidget | None = None) -> None:
        """Put the handle to the left of the content; not docked yet."""
        super().__init__(parent)
        self.content = content
        #: The strip that folds and unfolds; shown while docked.
        self.handle = FoldHandle(title)
        self.handle.clicked.connect(lambda _=False: self._toggle())
        #: Whether the content is folded away (only takes effect while docked).
        self.folded = False
        self.docked = False
        self._width = 0
        self._animation = QVariantAnimation(self)
        self._animation.setDuration(FOLD_MS)
        self._animation.setEasingCurve(QEasingCurve.InOutQuad)
        self._animation.valueChanged.connect(lambda value: content.setFixedWidth(value))
        self._animation.finished.connect(self._settle)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.handle)
        layout.addWidget(content)
        self.handle.hide()

    @property
    def folding(self) -> bool:
        """Whether the panel is moving."""
        return self._animation.state() == QVariantAnimation.Running

    def set_docked(self, docked: bool, width: int = 0) -> None:
        """Dock the content at the right with its handle, or let it fill the width.

        :param docked: Whether it is a panel.
        :param width: The width of the content while docked and unfolded.
        """
        self._animation.stop()
        self.docked = docked
        self._width = width
        self.handle.setVisible(docked)
        self.setSizePolicy(QSizePolicy.Fixed if docked else QSizePolicy.Preferred,
                           QSizePolicy.Preferred)
        self._settle()

    def set_folded(self, folded: bool, animate: bool = False) -> None:
        """Fold or unfold.

        :param folded: Whether the content is to be folded away.
        :param animate: Whether to move sideways; only when the panel is on screen.
        """
        self._animation.stop()
        start = self.content.width() if self.content.isVisible() else 0
        self.folded = folded
        self.handle.show_folded(folded)
        if not (animate and self.docked and self.isVisible()):
            self._settle()
            return
        self.content.setFixedWidth(start)
        self.content.show()
        self._animation.setStartValue(start)
        self._animation.setEndValue(0 if folded else self._width)
        self._animation.start()

    def _settle(self) -> None:
        """Give the content its final width and visibility."""
        if self.docked:
            self.content.setFixedWidth(self._width)
            self.content.setVisible(not self.folded)
        else:
            self.content.setMinimumWidth(0)
            self.content.setMaximumWidth(_NO_MAXIMUM)
            self.content.show()

    def _toggle(self) -> None:
        """Fold the other way, moving, and tell the window."""
        self.set_folded(not self.folded, animate=True)
        self.fold_changed.emit(self.folded)
