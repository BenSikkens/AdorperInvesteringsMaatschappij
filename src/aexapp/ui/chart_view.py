"""The chart area that can be zoomed and moved with the keyboard."""

from __future__ import annotations

import pyqtgraph as pg
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent

#: Key to view action; see :data:`aexapp.chartdata.VIEW_ACTIONS`.
KEY_ACTIONS = {
    Qt.Key_Left: "pan_back",
    Qt.Key_Right: "pan_forward",
    Qt.Key_Plus: "zoom_in",
    Qt.Key_Equal: "zoom_in",        # "+" is Shift+"=" on many keyboards
    Qt.Key_Minus: "zoom_out",
    Qt.Key_Home: "to_start",
    Qt.Key_End: "to_end",
}

#: Drawn only while the chart has the keyboard focus, so you can see where the keys act.
FOCUS_STYLE = "QGraphicsView {border: 2px solid transparent;} " \
              "QGraphicsView:focus {border: 2px solid #1a56b0;}"


class ChartView(pg.GraphicsLayoutWidget):
    """A pyqtgraph layout that takes the keyboard focus and turns keys into view actions.

    It is reached with Tab like any other control, shows a frame while it has the focus, and
    emits :attr:`view_action` for the keys of :data:`KEY_ACTIONS` and :attr:`day_step` for
    Shift with the left or right arrow. Other keys go to Qt as
    usual.
    """

    #: Emitted with an action name (see :data:`aexapp.chartdata.VIEW_ACTIONS`).
    view_action = Signal(str)
    #: Emitted with -1 or +1 when Shift+Left or Shift+Right selects another day.
    day_step = Signal(int)

    def __init__(self, parent=None) -> None:
        """Make the view focusable and give it a focus frame."""
        super().__init__(parent)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setStyleSheet(FOCUS_STYLE)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        """Handle the chart keys; pass everything else on.

        :param event: The key press.
        """
        if event.modifiers() & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier):
            super().keyPressEvent(event)
            return
        if event.modifiers() & Qt.ShiftModifier and event.key() in (Qt.Key_Left, Qt.Key_Right):
            self.day_step.emit(-1 if event.key() == Qt.Key_Left else 1)
            event.accept()
            return
        action = KEY_ACTIONS.get(Qt.Key(event.key()))
        if action is not None:
            self.view_action.emit(action)
            event.accept()
        else:
            super().keyPressEvent(event)
