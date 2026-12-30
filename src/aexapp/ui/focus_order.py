"""Tab order and visible focus, shared by the windows.

Qt visits controls in the order they were created, which is rarely the order a person
expects. The windows call :func:`set_tab_order` with the order they want, and use the styles
here so that the keyboard focus can always be seen.
"""

from __future__ import annotations

from collections.abc import Iterable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractButton, QWidget

from aexapp import colours

try:  # shiboken tells us whether the C++ half of a widget is still alive
    from shiboken6 import isValid
except ImportError:  # pragma: no cover - always present with PySide6
    def isValid(obj: object) -> bool:  # noqa: N802
        """Assume the object is alive."""
        return obj is not None

#: Colour of the frame drawn around the control that has the keyboard focus.
FOCUS_COLOUR = colours.FOCUS

#: Range buttons: the chosen one is bold with a dark frame and a light background, and the one
#: with the keyboard focus gets a blue frame, so the two states can be told apart.
RANGE_BUTTON_STYLE = (
    f"QPushButton:checked {{font-weight:bold; border:2px solid {colours.TEXT}; "
    f"background:{colours.SELECTION};}} "
    f"QPushButton:focus {{border:2px solid {FOCUS_COLOUR};}}"
)


def focus_frame_style(selector: str) -> str:
    """Return a style sheet that draws a frame around ``selector`` only while it has the focus.

    The frame is always there, transparent, so the widget does not change size when the
    focus arrives.

    :param selector: A Qt style sheet selector, such as ``"QTableView"``.
    :returns: The style sheet text.
    """
    return (f"{selector} {{border: 2px solid transparent;}} "
            f"{selector}:focus {{border: 2px solid {FOCUS_COLOUR};}}")


def set_tab_order(widgets: Iterable[QWidget | None]) -> None:
    """Make Tab visit the given widgets in this order.

    Widgets that are ``None`` are skipped. Widgets that are hidden or disabled stay in the
    chain, and Qt skips them while they are.

    :param widgets: The widgets, first to last.
    """
    chain = [w for w in widgets if w is not None]
    for first, second in zip(chain, chain[1:], strict=False):
        QWidget.setTabOrder(first, second)


def mark_only(buttons: Iterable[QAbstractButton], chosen: QAbstractButton | None) -> None:
    """Check ``chosen`` and uncheck every other button; with ``None`` uncheck them all.

    The range buttons are not a Qt exclusive group on purpose: Qt makes such a group a single
    Tab stop that is entered at its first button and left again, so the other buttons could
    only be reached with the arrow keys. Marking them by hand keeps each one a Tab stop.

    :param buttons: The checkable buttons that belong together.
    :param chosen: The one to mark, or ``None``.
    """
    for button in buttons:
        button.setChecked(button is chosen)


def tab_stops(first: QWidget) -> list[QWidget]:
    """Return the controls Tab would visit, starting at ``first``, once round.

    Hidden and disabled widgets and widgets that do not take Tab focus are left out, and so
    are widgets that hand their focus to another one (the viewport of a chart area, which is
    reached through the chart itself; a spin box is reached through its text field).

    :param first: The widget to start from; it is the first item if it takes Tab focus.
    :returns: The widgets in the order of Tab.
    """
    window = first.window()
    stops: list[QWidget] = []
    widget = first
    while True:
        if (widget.focusPolicy() & Qt.TabFocus and widget.isEnabled()
                and widget.focusProxy() is None
                and widget.isVisibleTo(window) and widget.window() is window):
            stops.append(widget)
        widget = widget.nextInFocusChain()
        if widget is first:
            return stops


def restore_focus(window: QWidget, target: QWidget | None, fallback: QWidget) -> None:
    """Bring a window to the front and give the focus back to a control in it.

    Used when a chart window closes: focus goes back to the control that opened it, or to
    ``fallback`` when that control is gone, hidden or disabled.

    :param window: The window to activate.
    :param target: The control that had the focus before, or ``None``.
    :param fallback: A control that always exists in the window.
    """
    window.activateWindow()
    window.raise_()
    if target is not None and isValid(target) and target.isEnabled() and target.isVisible():
        target.setFocus(Qt.OtherFocusReason)
    else:
        fallback.setFocus(Qt.OtherFocusReason)
