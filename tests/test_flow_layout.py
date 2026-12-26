"""Tests for the wrapping layout used for the chart's indicator controls (offscreen Qt)."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QPushButton, QWidget  # noqa: E402

from aexapp.ui.flow_layout import FlowLayout  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def make(n=6, width=100):
    """Build a widget holding ``n`` fixed-width buttons in a flow layout."""
    host = QWidget()
    layout = FlowLayout(host, spacing=10)
    buttons = []
    for i in range(n):
        button = QPushButton(f"b{i}")
        button.setFixedSize(width, 20)
        layout.addWidget(button)
        buttons.append(button)
    return host, layout, buttons


def test_minimum_width_is_the_widest_item_not_the_sum(qapp):
    """A row of many controls can be squeezed down to one control wide."""
    host, layout, _ = make()
    assert layout.minimumSize().width() == 100
    assert host.minimumSizeHint().width() == 100


def test_wraps_when_narrow_and_stays_on_one_row_when_wide(qapp):
    """Height grows as the width shrinks; nothing is lost."""
    host, layout, _ = make(6)  # keep the host alive: it owns the layout
    wide = layout.heightForWidth(2000)
    narrow = layout.heightForWidth(250)  # two per row: 3 rows
    assert wide == 20
    assert narrow == 20 * 3 + 10 * 2
    assert layout.heightForWidth(100) == 20 * 6 + 10 * 5  # one per row


def test_items_are_placed_in_rows_inside_the_width(qapp):
    """After layout, every widget lies within the width and rows do not overlap."""
    host, _, buttons = make(5)
    host.resize(250, host.layout().heightForWidth(250))
    host.show()
    qapp.processEvents()
    assert all(b.geometry().right() < 250 for b in buttons)
    assert [b.y() for b in buttons] == [0, 0, 30, 30, 60]
    assert buttons[2].x() == 0


def test_contents_can_be_removed_and_counted(qapp):
    """The usual layout API works: count, itemAt and takeAt."""
    host, layout, _ = make(3)  # keep the host alive: it owns the layout
    assert layout.count() == 3 and layout.itemAt(0) is not None and layout.itemAt(3) is None
    assert layout.takeAt(0) is not None and layout.count() == 2
    assert layout.takeAt(9) is None
