"""Dialog to choose the moving averages drawn over a price chart."""

from __future__ import annotations

from PySide6.QtGui import QIntValidator
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QWidget,
)

from aexapp.chartdata import MAX_PERIOD, PERIOD_PRESETS, Overlays


def _period_box(value: int) -> QComboBox:
    """Build an editable box with the preset periods, showing ``value``."""
    box = QComboBox()
    box.setEditable(True)
    box.addItems([str(p) for p in PERIOD_PRESETS])
    box.setValidator(QIntValidator(2, MAX_PERIOD))
    box.setCurrentText(str(value))
    box.setFixedWidth(90)
    return box


def _read_period(box: QComboBox, fallback: int) -> int:
    """Read a period from the box; an empty or invalid text gives ``fallback``."""
    try:
        return int(box.currentText())
    except ValueError:
        return fallback


class OverlayDialog(QDialog):
    """Lets the user switch the SMA and EMA on or off and set their periods.

    :param overlays: The current choice.
    :param parent: Optional Qt parent.
    """

    def __init__(self, overlays: Overlays, parent: QWidget | None = None) -> None:
        """Build the form."""
        super().__init__(parent)
        self.setWindowTitle("Moving averages")
        self._start = overlays
        self.sma_box = QCheckBox("Simple moving average (SMA)")
        self.sma_box.setChecked(overlays.sma)
        self.sma_period = _period_box(overlays.sma_period)
        self.ema_box = QCheckBox("Exponential moving average (EMA)")
        self.ema_box.setChecked(overlays.ema)
        self.ema_period = _period_box(overlays.ema_period)
        form = QFormLayout(self)
        for check, period in ((self.sma_box, self.sma_period), (self.ema_box, self.ema_period)):
            row = QHBoxLayout()
            row.addWidget(period)
            row.addWidget(QLabel("trading days"))
            row.addStretch(1)
            form.addRow(check, row)
        form.addRow(QLabel(f"Periods from 2 to {MAX_PERIOD}; type your own or pick a preset."))
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def overlays(self) -> Overlays:
        """Return the choice made in the dialog.

        :returns: The new settings; an empty period field keeps the old period.
        """
        return Overlays(
            self.sma_box.isChecked(),
            _read_period(self.sma_period, self._start.sma_period),
            self.ema_box.isChecked(),
            _read_period(self.ema_period, self._start.ema_period),
        )
