"""Demonstrate zooming and moving the chart with the keyboard (task 57).

Run from the project root::

    .venv/bin/python scripts/examples/keyboard_demo.py [PICTURE.png]

Works offline with made-up prices; it never touches your own data. The script opens a chart,
gives the chart the keyboard focus and sends real key presses to it (Left, Right, plus, minus,
Home, End), printing the time window after each one: first and last day shown and the number
of days. It then shows that a key press clears the range button like the mouse does, that
Ctrl and Alt combinations are left alone, that the chart and every range button can be reached
with Tab, and prints the help text that F1 opens. With a file name it saves a picture of the
chart after zooming in and moving back.

Needs a display, or ``QT_QPA_PLATFORM=offscreen``.
"""

import os
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402


def make_rows() -> list[PriceRow]:
    """Build 500 days of made-up prices that wave up and down.

    :returns: The rows, oldest first.
    """
    start = date(2025, 1, 1)
    rows = []
    for i in range(500):
        close = 50 + 10 * ((i % 60) / 60) + i / 20
        rows.append(PriceRow("DEMO.AS", start + timedelta(days=i), close, close + 1, close - 1,
                             close, close, 1000 + i))
    return rows


def shown(window: ChartWindow) -> str:
    """Describe the time window the chart shows now.

    :param window: The chart window.
    :returns: First day, last day and the number of days.
    """
    left, right = window.price_plot.viewRange()[0]
    first = datetime.fromtimestamp(left, UTC).date()
    last = datetime.fromtimestamp(right, UTC).date()
    return f"{first} to {last} ({(last - first).days} days)"


def main() -> None:
    """Send keys to a chart and print what happens."""
    app = QApplication.instance() or QApplication([])
    window = ChartWindow("DEMO.AS", "Demo Stock", make_rows())
    window.resize(1000, 640)
    window.show()
    window.glw.setFocus()
    print(f"Start (1Y range): {shown(window)}")
    for name, key in (("Left", Qt.Key_Left), ("Left", Qt.Key_Left), ("Right", Qt.Key_Right),
                      ("plus", Qt.Key_Plus), ("plus", Qt.Key_Plus), ("minus", Qt.Key_Minus),
                      ("Home", Qt.Key_Home), ("End", Qt.Key_End)):
        QTest.keyClick(window.glw, key)
        print(f"{name:>6}: {shown(window)}")
    marked = [label for label, b in window.range_buttons.items() if b.isChecked()]
    print(f"Range buttons marked after the keys: {marked or 'none'}")
    seen = []
    window.glw.view_action.connect(seen.append)
    QTest.keyClick(window.glw, Qt.Key_Left, Qt.ControlModifier)
    print(f"Ctrl+Left sent a chart action: {bool(seen)}")
    reachable = window.glw.focusPolicy() & Qt.TabFocus and all(
        b.focusPolicy() & Qt.TabFocus for b in window.range_buttons.values())
    print(f"Chart and all {len(window.range_buttons)} range buttons reachable with Tab: "
          f"{bool(reachable)}")
    print("\nHelp text (F1 or the 'Keyboard keys...' button):\n")
    print(window.keys_help())
    window.select_range("1Y")
    for key in (Qt.Key_Plus, Qt.Key_Left):
        QTest.keyClick(window.glw, key)
    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
        window.grab().save(str(path))
        print(f"\nPicture saved: {path}")
    window.close()
    app.processEvents()


if __name__ == "__main__":
    main()
