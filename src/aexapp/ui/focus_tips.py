"""Show a widget's tooltip when it gets keyboard focus.

Qt shows tooltips only when the mouse rests on a widget, so someone using the Tab key
would never see them. :class:`FocusTips` shows the tooltip next to the widget when it
gets focus from the keyboard, and hides it again when the focus leaves.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QPoint, Qt
from PySide6.QtWidgets import QToolTip, QWidget

_KEYBOARD = (Qt.TabFocusReason, Qt.BacktabFocusReason, Qt.ShortcutFocusReason)


class FocusTips(QObject):
    """Event filter that shows tooltips on keyboard focus.

    Install it on each widget with :meth:`watch`. Focus given by a mouse click does not
    show the tip (the mouse hover already does).

    :param parent: Owner; keeps the filter alive as long as the window.
    """

    def __init__(self, parent: QObject | None = None) -> None:
        """Create the filter with nothing watched yet."""
        super().__init__(parent)

    def watch(self, widget: QWidget) -> None:
        """Start showing ``widget``'s tooltip when it is reached with the keyboard.

        :param widget: The control to watch.
        """
        widget.installEventFilter(self)

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # noqa: N802
        """Show the tip on keyboard focus in, hide it on focus out; never swallow events."""
        if event.type() == QEvent.FocusIn and event.reason() in _KEYBOARD:
            text = obj.toolTip()
            if text:
                QToolTip.showText(obj.mapToGlobal(QPoint(0, obj.height())), text, obj)
        elif event.type() == QEvent.FocusOut:
            QToolTip.hideText()
        return False
