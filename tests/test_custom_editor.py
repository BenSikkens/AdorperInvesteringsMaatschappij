"""Tests for writing your own indicators and drawing them in a chart."""

import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from aexapp.custom_indicators import MAX_INDICATORS, CustomIndicator, name_problem  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.script_interpreter import PriceData  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402
from aexapp.ui.custom_editor import NOT_SAVED, CustomEditor  # noqa: E402
from aexapp.ui.custom_store import CustomStore, SharedCustom  # noqa: E402
from aexapp.ui.indicator_screen import IndicatorScreen, SharedIndicators  # noqa: E402

ON_PRICE = CustomIndicator("Average", 'line(sma(close, 3), "3 days")')
PANEL = CustomIndicator("Range & co", "panel(high - low)\nlevel(1)")


@pytest.fixture(scope="module")
def qapp():
    """Provide the one Qt application."""
    return QApplication.instance() or QApplication([])


@pytest.fixture
def rows():
    """Sixty days of rising prices."""
    day = date(2026, 1, 1)
    return [PriceRow("X", day + timedelta(n), 10 + n, 12 + n, 9 + n, 11 + n, 11 + n, 100)
            for n in range(60)]


class Memory:
    """A store that keeps the indicators in a list and can fail."""

    def __init__(self, *indicators, works=True):
        """Start with these."""
        self.saved = list(indicators)
        self.works = works

    def shared(self) -> SharedCustom:
        """Wrap the store as the app does."""
        def save(found):
            self.saved = list(found)
            return self.works

        return SharedCustom(CustomStore(lambda: self.saved, save))


def chart(shared, rows):
    """Open a shown chart with these indicators."""
    window = ChartWindow("X", "Some stock", rows, custom=shared)
    window.resize(1000, 800)
    window.show()
    QApplication.processEvents()
    return window


def test_a_chart_draws_price_lines_and_panels_of_your_own(qapp, rows):
    """line() goes on the price chart, panel() below it with its levels; both are read out."""
    window = chart(Memory(ON_PRICE, PANEL).shared(), rows)
    assert list(window.custom_boxes) == ["Average", "Range & co"]
    assert window.custom_boxes["Range & co"].text() == "Range && co"
    assert window.legend.isVisible()
    panel = window._custom_pool[0]
    assert panel.isVisible() and len(panel.listDataItems()) == 1
    assert "Average 3 days 69.00" in window.readout.text()
    assert "Range & co 3.00" in window.readout.text()
    low, high = panel.viewRange()[1]
    assert low < 1 and high > 3          # the level stays in view
    window.close()


def test_the_tick_box_switches_it_off_and_on(qapp, rows):
    """Like a built-in one; the choice is saved."""
    memory = Memory(ON_PRICE, PANEL)
    window = chart(memory.shared(), rows)
    window.custom_boxes["Range & co"].setChecked(False)
    QApplication.processEvents()
    assert not window._custom_pool[0].isVisible()
    assert [i.on for i in memory.saved] == [True, False]
    window.custom_boxes["Average"].setChecked(False)
    assert window.custom_results == {} and "Average" not in window.readout.text()
    window.custom_boxes["Range & co"].setChecked(True)
    QApplication.processEvents()
    assert window._custom_pool[0].isVisible() and len(window._custom_pool) == 1
    window.close()


def test_a_script_with_a_mistake_is_said_and_the_rest_is_drawn(qapp, rows):
    """The chart keeps working."""
    window = chart(Memory(CustomIndicator("Broken", "panel(clsoe)"), ON_PRICE).shared(), rows)
    assert window.custom_notice.isVisible()
    assert '"Broken" is not drawn. Line 1' in window.custom_notice.text()
    assert list(window.custom_results) == ["Average"]
    window.close()


def test_an_index_without_prices_and_a_chart_without_indicators(qapp, rows):
    """Nothing to draw is no problem, and without a store there is no button."""
    empty = chart(Memory(ON_PRICE).shared(), [])
    assert not empty.custom_button.isEnabled()
    plain = chart(None, rows)
    assert not plain.custom_button.isVisible()
    empty.close()
    plain.close()


def test_writing_an_indicator_shows_mistakes_and_a_preview(qapp, rows):
    """The check follows the typing; a correct script lists its last values."""
    data = PriceData.from_rows(rows)
    editor = CustomEditor(Memory().shared(), ("Some stock", [r.date for r in rows], data))
    assert editor.editing is None and editor.name_box.text() == "My indicator"
    assert editor.table.rowCount() == 30 and editor.table.item(0, 0).text() == "2026-03-01"
    editor.script_box.setPlainText("panel(clsoe)")
    assert editor._timer.isActive()
    assert editor.check().startswith("Line 1")
    assert editor.problem_label.text().startswith("Line 1")
    assert not editor.save_button.isEnabled() and editor.table.rowCount() == 0
    editor.script_box.setPlainText('panel(close, "Close")')
    assert editor.check() is None
    assert editor.table.horizontalHeaderItem(1).text() == "Close"
    assert editor.table.item(0, 1).text() == "70.00"


def test_saving_adds_it_to_the_chart_and_the_checklist(qapp, rows):
    """Saved indicators appear at once, ticked."""
    memory = Memory()
    shared = memory.shared()
    window = chart(shared, rows)
    store = SharedIndicators(type("S", (), {"load": lambda s: None, "save": lambda s, c: True})())
    store._current = __import__("aexapp.chartdata").chartdata.IndicatorSettings()
    screen = IndicatorScreen(store, custom=shared)
    window.custom_button.click()
    editor = window.custom_editor
    editor.name_box.setText("  Mine ")
    assert editor.save()
    assert [(i.name, i.on) for i in memory.saved] == [("Mine", True)]
    assert list(window.custom_boxes) == ["Mine"] == list(screen.custom_boxes)
    screen.custom_boxes["Mine"].setChecked(False)
    assert not window.custom_boxes and not window.custom_results
    editor.close()
    assert window.custom_editor is None
    screen.edit_custom()
    assert screen.custom_editor.preview_label.text().startswith("Open this window from a chart")
    screen.custom_editor.close()
    window.close()


@pytest.mark.parametrize(("name", "said"), [
    ("", "Give the indicator a name."), ("x" * 41, "at most 40"), ("average", "already have"),
])
def test_names_are_checked(name, said):
    """Empty, too long and double names are refused."""
    assert said in name_problem(name, ["Average"])


def test_a_double_name_and_a_full_list_are_refused(qapp):
    """The reason is shown and nothing is saved."""
    memory = Memory(*(CustomIndicator(f"n{i}", "line(close)") for i in range(MAX_INDICATORS)))
    editor = CustomEditor(memory.shared())
    editor.name_box.setText("N1")
    assert not editor.save() and "already" in editor.problem_label.text()
    editor._loaded = (editor.name_box.text(), editor.script_box.toPlainText())
    editor.new()
    assert not editor.save() and "room for" in editor.problem_label.text()
    assert len(memory.saved) == MAX_INDICATORS


def test_unsaved_changes_are_not_thrown_away_without_asking(qapp, monkeypatch):
    """Choosing another indicator or closing asks first; no keeps the text."""
    memory = Memory(ON_PRICE, PANEL)
    editor = CustomEditor(memory.shared())
    editor.show()
    editor.script_box.setPlainText("line(open)")
    answers = [QMessageBox.No, QMessageBox.No, QMessageBox.Yes]
    monkeypatch.setattr(QMessageBox, "question", lambda *a: answers.pop(0))
    editor.list.setCurrentRow(1)
    assert editor.editing == 0 and editor.list.currentRow() == 0
    editor.close_button.click()
    assert editor.isVisible()
    editor.list.setCurrentRow(1)
    assert editor.editing == 1 and editor.name_box.text() == "Range & co"


def test_delete_asks_and_a_failed_save_is_said(qapp, monkeypatch):
    """Deleting needs a yes; a store that fails is named in plain words."""
    memory = Memory(ON_PRICE, works=False)
    editor = CustomEditor(memory.shared())
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.No)
    editor.delete()
    assert memory.saved == [ON_PRICE]
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.Yes)
    editor.delete()
    assert memory.saved == [] and editor.problem_label.text() == NOT_SAVED
    assert editor.editing is None
