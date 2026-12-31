"""The window to write and try your own indicators."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import date
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from aexapp import colours
from aexapp.custom_indicators import (
    MAX_INDICATORS,
    MAX_NAME,
    CustomIndicator,
    IndicatorFileError,
    export_indicator,
    import_indicator,
    name_problem,
)
from aexapp.script_interpreter import PriceData, run
from aexapp.ui.custom_help import CustomHelp
from aexapp.ui.custom_store import SharedCustom

#: How many days the preview lists.
PREVIEW_DAYS = 30
#: How long typing has to pause before the script is checked, in milliseconds.
CHECK_DELAY = 250
NEW_NAME = "My indicator"
NEW_SCRIPT = 'line(sma(close, 20), "20 day average")\n'
NO_CHART = "Open this window from a chart to see the values on its prices."
FILE_FILTER = "Indicator (*.txt);;All files (*)"
NOT_SAVED = "Your indicators could not be saved, so they are forgotten when you close the app."


class CustomEditor(QDialog):
    """A list of your indicators, a script box with its mistakes, and a preview.

    :param shared: The indicators to show and change.
    :param preview: ``(name, dates, prices)`` of the chart it was opened from, or ``None``.
    :param parent: The window it belongs to.
    :param language: The language the reference opens in (``"en"`` or ``"nl"``).
    """

    def __init__(self, shared: SharedCustom,
                 preview: tuple[str, Sequence[date], PriceData] | None = None,
                 parent: QWidget | None = None, language: str = "en") -> None:
        """Build the window and show the first indicator."""
        super().__init__(parent)
        self.setWindowTitle("My indicators")
        self.resize(820, 640)
        self._shared = shared
        self._preview = preview
        self._language = language
        #: The open language reference, or ``None``.
        self.help_window: CustomHelp | None = None
        #: The position of the indicator being edited, or ``None`` for a new one.
        self.editing: int | None = None
        self._loaded = ("", "")

        self.list = QListWidget()
        self.list.setAccessibleName("My indicators")
        self.list.setMaximumWidth(220)
        self.new_button = QPushButton("New")
        self.delete_button = QPushButton("Delete")
        self.new_button.clicked.connect(lambda: self.new())
        self.delete_button.clicked.connect(lambda: self.delete())
        left_buttons = QHBoxLayout()
        left_buttons.addWidget(self.new_button)
        left_buttons.addWidget(self.delete_button)
        #: Buttons below the list; the window adds more here.
        self.left = QVBoxLayout()
        self.left.addWidget(self.list, 1)
        self.left.addLayout(left_buttons)
        self.import_button = QPushButton("Import...")
        self.export_button = QPushButton("Export...")
        self.import_button.clicked.connect(lambda: self.choose_import())
        self.export_button.clicked.connect(lambda: self.choose_export())
        file_buttons = QHBoxLayout()
        file_buttons.addWidget(self.import_button)
        file_buttons.addWidget(self.export_button)
        self.left.addLayout(file_buttons)

        self.name_box = QLineEdit()
        self.name_box.setMaxLength(MAX_NAME)
        name_label = QLabel("&Name")
        name_label.setBuddy(self.name_box)
        self.script_box = QPlainTextEdit()
        self.script_box.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.script_box.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.script_box.setTabChangesFocus(True)
        script_label = QLabel("&Script")
        script_label.setBuddy(self.script_box)
        #: Says what is wrong with the script, or that it is fine.
        self.problem_label = QLabel()
        self.problem_label.setWordWrap(True)
        self.problem_label.setAccessibleName("Script check")
        #: The last values the script gives on the chart's prices.
        self.table = QTableWidget()
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAccessibleName("Preview of the values")
        self.table.verticalHeader().hide()
        self.preview_label = QLabel()
        self.preview_label.setWordWrap(True)
        warning = QLabel(shared.warning())
        warning.setStyleSheet(f"color:{colours.LOSS};")
        warning.setWordWrap(True)
        warning.setVisible(bool(warning.text()))
        #: Says that damaged entries of the saved indicators are left out.
        self.warning_label = warning
        self.save_button = QPushButton("Save")
        self.save_button.clicked.connect(lambda: self.save())
        self.close_button = QPushButton("Close")
        self.close_button.clicked.connect(self.reject)
        #: The buttons under the preview; the window adds more here.
        self.bottom = QHBoxLayout()
        self.help_button = QPushButton("Help")
        self.help_button.clicked.connect(lambda: self.show_help())
        self.bottom.addWidget(self.help_button)
        self.bottom.addStretch(1)
        self.bottom.addWidget(self.save_button)
        self.bottom.addWidget(self.close_button)

        right = QVBoxLayout()
        right.addWidget(self.warning_label)
        right.addWidget(name_label)
        right.addWidget(self.name_box)
        right.addWidget(script_label)
        right.addWidget(self.script_box, 2)
        right.addWidget(self.problem_label)
        right.addWidget(self.preview_label)
        right.addWidget(self.table, 3)
        right.addLayout(self.bottom)
        layout = QHBoxLayout(self)
        layout.addLayout(self.left)
        layout.addLayout(right, 1)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(CHECK_DELAY)
        self._timer.timeout.connect(self.check)
        self.script_box.textChanged.connect(self._timer.start)
        self._fill_list()
        if shared.load():
            self.show_indicator(0)
        else:
            self.new()
        self.list.currentRowChanged.connect(self._picked)

    # -- the list --------------------------------------------------------------------

    def _fill_list(self) -> None:
        """Show the names of the saved indicators."""
        self.list.blockSignals(True)
        self.list.clear()
        self.list.addItems([i.name + (" (has a mistake)" if i.problem else "")
                            for i in self._shared.load()])
        self.list.blockSignals(False)

    def _show(self, name: str, script: str, position: int | None) -> None:
        """Put a name and script in the boxes.

        :param name: The name.
        :param script: The script.
        :param position: Where it is in the list, or ``None`` when it is new.
        """
        self.editing = position
        self.name_box.setText(name)
        self.script_box.setPlainText(script)
        self._loaded = (name, script) if position is not None else ("", NEW_SCRIPT)
        self.delete_button.setEnabled(position is not None)
        self.list.blockSignals(True)
        self.list.setCurrentRow(-1 if position is None else position)
        self.list.blockSignals(False)
        self.check()

    def show_indicator(self, position: int) -> None:
        """Edit a saved indicator.

        :param position: Its place in the list.
        """
        found = self._shared.load()[position]
        self._show(found.name, found.script, position)

    def _picked(self, row: int) -> None:
        """Switch to the indicator chosen in the list, unless changes are to be kept.

        :param row: The chosen row.
        """
        if row < 0 or row == self.editing:
            return
        if self.may_discard():
            self.show_indicator(row)
        else:
            self.list.setCurrentRow(-1 if self.editing is None else self.editing)

    def new(self) -> None:
        """Start a new indicator with an example script."""
        if not self.may_discard():
            return
        taken = {i.name for i in self._shared.load()}
        name, number = NEW_NAME, 1
        while name in taken:
            number += 1
            name = f"{NEW_NAME} {number}"
        self._show(name, NEW_SCRIPT, None)
        self._loaded = (name, NEW_SCRIPT)
        self.name_box.setFocus(Qt.OtherFocusReason)

    @property
    def changed_but_not_saved(self) -> bool:
        """Whether the boxes differ from what was loaded."""
        return (self.name_box.text(), self.script_box.toPlainText()) != self._loaded

    def may_discard(self) -> bool:
        """Ask before unsaved changes are thrown away.

        :returns: Whether to go on.
        """
        if not self.changed_but_not_saved:
            return True
        answer = QMessageBox.question(
            self, "Unsaved changes", "Throw away the changes you have not saved?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        return answer == QMessageBox.Yes

    def reject(self) -> None:
        """Close, asking first when there are unsaved changes."""
        if self.may_discard():
            super().reject()

    # -- checking and saving ---------------------------------------------------------

    def check(self) -> str | None:
        """Show what is wrong with the script, and the preview when nothing is.

        :returns: The problem, or ``None``.
        """
        self._timer.stop()
        script = self.script_box.toPlainText()
        problem = CustomIndicator("", script).problem
        self.problem_label.setText(problem or "The script is correct.")
        self.problem_label.setStyleSheet(f"color:{colours.LOSS if problem else colours.GAIN};")
        self.save_button.setEnabled(problem is None)
        self.export_button.setEnabled(problem is None)
        self._show_preview(None if problem else script)
        return problem

    def _show_preview(self, script: str | None) -> None:
        """List the last values of a correct script.

        :param script: The script, or ``None`` to empty the preview.
        """
        self.table.setRowCount(0)
        self.table.setColumnCount(0)
        if self._preview is None:
            self.preview_label.setText(NO_CHART)
            return
        name, dates, data = self._preview
        self.preview_label.setText(f"Preview on {name}, newest day first:")
        if script is None:
            return
        outcome = run(script, data)
        if outcome.error:
            self.preview_label.setText(outcome.error)
            return
        headings = ["Date", *(label or self.name_box.text() for label, _ in outcome.outputs)]
        days = range(len(dates) - 1, max(len(dates) - PREVIEW_DAYS, 0) - 1, -1)
        self.table.setColumnCount(len(headings))
        self.table.setHorizontalHeaderLabels(headings)
        self.table.setRowCount(len(days))
        for row, i in enumerate(days):
            cells = [dates[i].isoformat()] + [
                "-" if series[i] is None else f"{series[i]:,.2f}" for _, series in outcome.outputs]
            for column, text in enumerate(cells):
                self.table.setItem(row, column, QTableWidgetItem(text))
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)

    def save(self) -> bool:
        """Keep the indicator in the boxes.

        :returns: Whether it was accepted; a mistake is shown instead.
        """
        if self.check() is not None:
            return False
        indicators = list(self._shared.load())
        name = self.name_box.text().strip()
        others = [i.name for n, i in enumerate(indicators) if n != self.editing]
        problem = name_problem(name, others)
        if problem is None and self.editing is None and len(indicators) >= MAX_INDICATORS:
            problem = f"There is room for {MAX_INDICATORS} indicators; delete one first."
        if problem:
            self.problem_label.setText(problem)
            self.problem_label.setStyleSheet(f"color:{colours.LOSS};")
            return False
        script = self.script_box.toPlainText()
        if self.editing is None:
            indicators.append(CustomIndicator(name, script))
            position = len(indicators) - 1
        else:
            position = self.editing
            indicators[position] = replace(indicators[position], name=name, script=script)
        self.keep(indicators, position)
        return True

    def keep(self, indicators: Sequence[CustomIndicator], position: int | None) -> None:
        """Save all indicators and show one of them.

        :param indicators: All of them.
        :param position: Which to edit next, or ``None`` for a new one.
        """
        saved = self._shared.save(indicators)
        self._fill_list()
        self._loaded = (self.name_box.text(), self.script_box.toPlainText())
        if position is None:
            self.new()
        else:
            self.show_indicator(position)
        if not saved:
            self.problem_label.setText(NOT_SAVED)
            self.problem_label.setStyleSheet(f"color:{colours.LOSS};")

    def show_help(self) -> None:
        """Open the language reference next to the editor."""
        if self.help_window is None:
            self.help_window = CustomHelp(self._language, self)
        self.help_window.show()
        self.help_window.raise_()

    # -- files -----------------------------------------------------------------------

    def choose_export(self) -> None:
        """Ask for a file and write the indicator in the boxes to it."""
        name = self.name_box.text().strip()
        path, _ = QFileDialog.getSaveFileName(
            self, "Export indicator", "indicator.txt", FILE_FILTER)
        if path:
            self.export_to(Path(path), CustomIndicator(name, self.script_box.toPlainText()))

    def export_to(self, path: Path, indicator: CustomIndicator) -> None:
        """Write an indicator to a file and say how it went.

        :param path: The file.
        :param indicator: What to write.
        """
        try:
            export_indicator(indicator, path)
        except IndicatorFileError as exc:
            QMessageBox.warning(self, "Export indicator", str(exc))
            return
        self.problem_label.setStyleSheet(f"color:{colours.GAIN};")
        self.problem_label.setText(f"Exported to {path}.")

    def choose_import(self) -> None:
        """Ask for a file and add the indicator in it."""
        path, _ = QFileDialog.getOpenFileName(self, "Import indicator", "", FILE_FILTER)
        if path:
            self.import_from(Path(path))

    def import_from(self, path: Path) -> bool:
        """Add the indicator of a file.

        :param path: The file.
        :returns: Whether it was added; a warning says why not.
        """
        if not self.may_discard():
            return False
        indicators = list(self._shared.load())
        try:
            if len(indicators) >= MAX_INDICATORS:
                raise IndicatorFileError(
                    f"There is room for {MAX_INDICATORS} indicators; delete one first.")
            indicators.append(import_indicator(path, [i.name for i in indicators]))
        except IndicatorFileError as exc:
            QMessageBox.warning(self, "Import indicator", str(exc))
            return False
        self._loaded = (self.name_box.text(), self.script_box.toPlainText())
        self.keep(indicators, len(indicators) - 1)
        return True

    def delete(self) -> None:
        """Remove the indicator being edited, after asking."""
        if self.editing is None:
            return
        indicators = list(self._shared.load())
        answer = QMessageBox.question(
            self, "Delete indicator", f'Delete "{indicators[self.editing].name}"?',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer != QMessageBox.Yes:
            return
        del indicators[self.editing]
        self.keep(indicators, 0 if indicators else None)
