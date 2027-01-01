"""A notice shown while the app adds something to a database of an earlier version."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel

from aexapp.branding import SHORT_NAME

#: What the notice says.
PREPARING = (
    "Preparing your price database. This happens once and can take a minute; "
    "your prices are kept."
)


def show_preparing() -> QLabel:
    """Show the notice and paint it before the slow work starts.

    :returns: The notice; close it when the work is done.
    """
    notice = QLabel(PREPARING)
    notice.setWindowTitle(SHORT_NAME)
    notice.setAlignment(Qt.AlignCenter)
    notice.setWordWrap(True)
    notice.setMargin(24)
    notice.setMinimumWidth(420)
    notice.show()
    # The work that follows blocks this thread, so the window has to be painted now.
    for _ in range(3):
        QApplication.processEvents()
    notice.repaint()
    return notice
