"""Dialogs to choose the indicators drawn over a price chart."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import QDate
from PySide6.QtGui import QIntValidator
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QSpinBox,
    QWidget,
)

from aexapp.chartdata import (
    BOLLINGER_MAX_DEVIATIONS,
    BOLLINGER_MIN_DEVIATIONS,
    MACD_MAX_PERIOD,
    MACD_MIN_PERIOD,
    MAX_PERIOD,
    PERIOD_PRESETS,
    STOCH_MAX_PERIOD,
    STOCH_MIN_PERIOD,
    BollingerSetting,
    FibonacciSetting,
    MacdSetting,
    Overlays,
    StochasticSetting,
)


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
    :param only: ``"sma"`` or ``"ema"`` to offer that average alone; the other keeps its
        choice.
    """

    def __init__(self, overlays: Overlays, parent: QWidget | None = None,
                 only: str | None = None) -> None:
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
            if only is not None and check is not (self.sma_box if only == "sma" else self.ema_box):
                form.setRowVisible(check, False)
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


class BollingerDialog(QDialog):
    """Lets the user switch the Bollinger Bands on or off and set period and deviations.

    :param setting: The current choice.
    :param parent: Optional Qt parent.
    """

    def __init__(self, setting: BollingerSetting, parent: QWidget | None = None) -> None:
        """Build the form."""
        super().__init__(parent)
        self.setWindowTitle("Bollinger Bands")
        self._start = setting
        self.on_box = QCheckBox("Show Bollinger Bands")
        self.on_box.setChecked(setting.on)
        self.period = _period_box(setting.period)
        self.deviations = QDoubleSpinBox()
        self.deviations.setRange(BOLLINGER_MIN_DEVIATIONS, BOLLINGER_MAX_DEVIATIONS)
        self.deviations.setSingleStep(0.5)
        self.deviations.setDecimals(1)
        self.deviations.setValue(setting.deviations)
        form = QFormLayout(self)
        form.addRow(self.on_box)
        row = QHBoxLayout()
        row.addWidget(self.period)
        row.addWidget(QLabel("trading days (middle band is the simple moving average)"))
        row.addStretch(1)
        form.addRow("Period", row)
        form.addRow("Standard deviations", self.deviations)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def setting(self) -> BollingerSetting:
        """Return the choice made in the dialog.

        :returns: The new settings; an empty period field keeps the old period.
        """
        return BollingerSetting(
            self.on_box.isChecked(),
            _read_period(self.period, self._start.period),
            self.deviations.value(),
        )


class MacdDialog(QDialog):
    """Lets the user switch the MACD panel on or off and set its three periods.

    :param setting: The current choice.
    :param parent: Optional Qt parent.
    """

    def __init__(self, setting: MacdSetting, parent: QWidget | None = None) -> None:
        """Build the form."""
        super().__init__(parent)
        self.setWindowTitle("MACD")
        self.on_box = QCheckBox("Show MACD panel")
        self.on_box.setChecked(setting.on)
        form = QFormLayout(self)
        form.addRow(self.on_box)
        self.fast = self._spin(setting.fast)
        self.slow = self._spin(setting.slow)
        self.signal = self._spin(setting.signal)
        form.addRow("Fast EMA (days)", self.fast)
        form.addRow("Slow EMA (days)", self.slow)
        form.addRow("Signal EMA (days)", self.signal)
        form.addRow(QLabel(f"Periods from {MACD_MIN_PERIOD} to {MACD_MAX_PERIOD}; "
                           "the slow EMA must be slower than the fast one."))
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    @staticmethod
    def _spin(value: int) -> QSpinBox:
        """Build a spin box for one period."""
        box = QSpinBox()
        box.setRange(MACD_MIN_PERIOD, MACD_MAX_PERIOD)
        box.setValue(value)
        return box

    def setting(self) -> MacdSetting:
        """Return the choice made in the dialog.

        :returns: The new settings; if fast is not below slow the two are put in order.
        """
        return MacdSetting(self.on_box.isChecked(), self.fast.value(), self.slow.value(),
                           self.signal.value())


class StochasticDialog(QDialog):
    """Lets the user switch the Stochastic Oscillator panel on or off and set its periods.

    :param setting: The current choice.
    :param parent: Optional Qt parent.
    """

    def __init__(self, setting: StochasticSetting, parent: QWidget | None = None) -> None:
        """Build the form."""
        super().__init__(parent)
        self.setWindowTitle("Stochastic Oscillator")
        self.on_box = QCheckBox("Show Stochastic Oscillator panel")
        self.on_box.setChecked(setting.on)
        form = QFormLayout(self)
        form.addRow(self.on_box)
        self.k = self._spin(setting.k)
        self.d = self._spin(setting.d)
        self.smooth = self._spin(setting.smooth)
        form.addRow("%K period (days)", self.k)
        form.addRow("%D period (days)", self.d)
        form.addRow("Smoothing of %K (days)", self.smooth)
        form.addRow(QLabel(f"Periods from {STOCH_MIN_PERIOD} to {STOCH_MAX_PERIOD}; "
                           "a smoothing of 1 gives the fast version."))
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    @staticmethod
    def _spin(value: int) -> QSpinBox:
        """Build a spin box for one period."""
        box = QSpinBox()
        box.setRange(STOCH_MIN_PERIOD, STOCH_MAX_PERIOD)
        box.setValue(value)
        return box

    def setting(self) -> StochasticSetting:
        """Return the choice made in the dialog.

        :returns: The new settings.
        """
        return StochasticSetting(self.on_box.isChecked(), self.k.value(), self.d.value(),
                                 self.smooth.value())


class FibonacciDialog(QDialog):
    """Lets the user switch the Fibonacci levels on or off and choose the swing they use.

    The swing is the highest and the lowest price between two days. Without a choice the
    latest days are used.

    :param setting: The current choice.
    :param first: The first day with stored prices (the earliest day that can be chosen).
    :param last: The last day with stored prices.
    :param parent: Optional Qt parent.
    """

    def __init__(self, setting: FibonacciSetting, first: date, last: date,
                 parent: QWidget | None = None) -> None:
        """Build the form."""
        super().__init__(parent)
        self.setWindowTitle("Fibonacci retracement")
        self.on_box = QCheckBox("Show Fibonacci levels")
        self.on_box.setChecked(setting.on)
        self.manual_box = QCheckBox("Choose the days of the swing myself")
        self.manual_box.setChecked(setting.manual)
        self.start = self._date_box(setting.start or first, first, last)
        self.end = self._date_box(setting.end or last, first, last)
        self.manual_box.toggled.connect(self._enable_dates)
        form = QFormLayout(self)
        form.addRow(self.on_box)
        form.addRow(self.manual_box)
        form.addRow("From day", self.start)
        form.addRow("To day", self.end)
        form.addRow(QLabel("The highest and the lowest price between the two days are the\n"
                           "swing. Without a choice the latest 120 days are used."))
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)
        self._enable_dates(self.manual_box.isChecked())

    @staticmethod
    def _date_box(value: date, first: date, last: date) -> QDateEdit:
        """Build a date box limited to the days with stored prices."""
        box = QDateEdit()
        box.setCalendarPopup(True)
        box.setDisplayFormat("yyyy-MM-dd")
        box.setDateRange(QDate(first.year, first.month, first.day),
                         QDate(last.year, last.month, last.day))
        value = min(last, max(first, value))
        box.setDate(QDate(value.year, value.month, value.day))
        return box

    def _enable_dates(self, manual: bool) -> None:
        """Let the two date boxes be used only when the swing is chosen by hand."""
        self.start.setEnabled(manual)
        self.end.setEnabled(manual)

    def setting(self) -> FibonacciSetting:
        """Return the choice made in the dialog.

        :returns: The new settings; the two days are put in order.
        """
        if not self.manual_box.isChecked():
            return FibonacciSetting(self.on_box.isChecked())
        return FibonacciSetting(self.on_box.isChecked(), self.start.date().toPython(),
                                self.end.date().toPython())
