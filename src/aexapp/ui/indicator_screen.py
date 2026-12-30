"""One screen to choose which indicators the charts show, and the choice all charts share."""

from __future__ import annotations

import logging

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from aexapp import colours
from aexapp.chartdata import PANEL_SWITCHES, PRICE_SWITCHES, IndicatorSettings, is_on, switched
from aexapp.explanations import DEFAULT_LANGUAGE, texts
from aexapp.ui.chart_window import SAVE_FAILED, IndicatorStore
from aexapp.ui.focus_tips import FocusTips
from aexapp.ui.theme import letter_group_title

log = logging.getLogger(__name__)


class SharedIndicators(QObject):
    """The indicator choice that every chart and the settings screen show.

    It has the ``load`` and ``save`` of an :class:`~aexapp.ui.chart_window.IndicatorStore`,
    keeps the choice in memory (so it still applies when saving fails) and tells everyone
    who listens when it changes.

    :param store: Where the choice is kept between runs.
    :param parent: Optional Qt parent.
    """

    #: The new :class:`~aexapp.chartdata.IndicatorSettings`.
    changed = Signal(object)

    def __init__(self, store: IndicatorStore, parent: QObject | None = None) -> None:
        """Read nothing yet."""
        super().__init__(parent)
        self._store = store
        self._current: IndicatorSettings | None = None

    def load(self) -> IndicatorSettings:
        """Return the choice, reading it from the store the first time.

        :returns: The choice; the defaults if it cannot be read.
        """
        if self._current is None:
            try:
                self._current = self._store.load()
            except Exception:  # noqa: BLE001 - a bad store must never stop a chart
                log.exception("Could not read the saved indicator choice")
                self._current = IndicatorSettings()
        return self._current

    def save(self, chosen: IndicatorSettings) -> bool:
        """Keep a new choice, save it and pass it on.

        :param chosen: The complete choice.
        :returns: ``False`` if it could not be saved.
        """
        self._current = chosen
        try:
            saved = bool(self._store.save(chosen))
        except Exception:  # noqa: BLE001 - reported by the caller in plain words
            log.exception("Could not save the indicator choice")
            saved = False
        self.changed.emit(chosen)
        return saved


class IndicatorScreen(QDialog):
    """A tick box per indicator, grouped by where it is drawn; a tick applies at once.

    :param shared: The choice to show and change.
    :param language: Language of the names and tooltips (``"en"`` or ``"nl"``).
    :param parent: The window the screen belongs to.
    """

    def __init__(self, shared: SharedIndicators, language: str = DEFAULT_LANGUAGE,
                 parent: QWidget | None = None) -> None:
        """Build the two groups of tick boxes."""
        super().__init__(parent)
        self.setWindowTitle("Indicator settings")
        self._shared = shared
        explained = {item.key: item for item in texts(language).explanations}
        self._tips = FocusTips(self)
        #: The tick box of every indicator, by its key.
        self.boxes: dict[str, QCheckBox] = {}

        columns = QHBoxLayout()
        for title, keys in (("Lines on the price chart", PRICE_SWITCHES),
                            ("Panels below the chart", PANEL_SWITCHES)):
            group = QGroupBox(title)
            column = QVBoxLayout(group)
            for key in keys:
                box = QCheckBox(explained[key].name)
                box.setToolTip(explained[key].tip)
                box.setAccessibleDescription(explained[key].tip)
                self._tips.watch(box)
                box.toggled.connect(lambda on, chosen=key: self._toggled(chosen, on))
                self.boxes[key] = box
                column.addWidget(box)
            column.addStretch(1)
            letter_group_title(group)
            columns.addWidget(group)

        note = QLabel("A tick shows the indicator in every chart, at once. The volume chart "
                      "is always shown. Periods and other numbers are set in the chart.")
        note.setWordWrap(True)
        self.save_notice = QLabel(SAVE_FAILED)
        self.save_notice.setStyleSheet(f"color:{colours.LOSS};")
        self.save_notice.setWordWrap(True)
        self.save_notice.hide()
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(note)
        layout.addLayout(columns)
        layout.addWidget(self.save_notice)
        layout.addWidget(buttons)
        self._show(shared.load())
        shared.changed.connect(self._show)
        self.boxes[PRICE_SWITCHES[0]].setFocus(Qt.OtherFocusReason)

    def _show(self, chosen: IndicatorSettings) -> None:
        """Make the tick boxes match a choice without applying it again.

        :param chosen: The choice.
        """
        for key, box in self.boxes.items():
            box.blockSignals(True)
            box.setChecked(is_on(chosen, key))
            box.blockSignals(False)

    def _toggled(self, key: str, on: bool) -> None:
        """Apply and save one tick.

        :param key: The indicator.
        :param on: Whether it is ticked now.
        """
        saved = self._shared.save(switched(self._shared.load(), key, on))
        self.save_notice.setVisible(not saved)
