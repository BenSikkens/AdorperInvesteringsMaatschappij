"""The window behind "Settings" on the start page."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from aexapp.ui.start_page import press_on_enter


class SettingsDialog(QDialog):
    """Linked time axes, software rendering and the way to the indicator settings.

    The main window connects the boxes; this only lays them out.

    :param parent: Optional Qt parent.
    """

    #: The indicator settings were asked for.
    indicators_chosen = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        """Build the boxes and buttons."""
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setMinimumWidth(440)
        self.link_box = QCheckBox("Link time axes of open charts")
        self.link_box.setToolTip(
            "When on, zooming or moving one chart window does the same in all other open "
            "chart windows."
        )
        self.rendering_box = QCheckBox("Software rendering (for old graphics drivers)")
        self.rendering_box.setToolTip(
            "Turn this on if charts are blank, garbled or very slow. "
            "It takes effect the next time you start the app."
        )
        self.rendering_note = QLabel()
        self.rendering_note.setWordWrap(True)
        self.indicator_button = QPushButton("Indicator settings...")
        self.indicator_button.setToolTip("Choose which indicators the charts offer.")
        press_on_enter(self.indicator_button)
        self.indicator_button.clicked.connect(lambda _=False: self.indicators_chosen.emit())
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        for widget in (self.link_box, self.rendering_box, self.rendering_note,
                       self.indicator_button, buttons):
            layout.addWidget(widget)
