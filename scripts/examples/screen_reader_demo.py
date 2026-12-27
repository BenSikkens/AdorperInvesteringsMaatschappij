"""Demonstrate what a screen reader gets from the watchlist and the chart (task 59).

Run from the project root::

    .venv/bin/python scripts/examples/screen_reader_demo.py [PICTURE.png]

Works offline with made-up prices; it never touches your own data. A screen reader does not
see pictures, so the script asks Qt's accessibility interface (the same one NVDA and Orca
use) what it would read: the text of the sparkline cells of a watchlist, the summary of a
chart, and the figures of the selected day, first with no indicator and then with the moving
average and the RSI on. It steps through days with Shift+Left and Shift+Right the way a
keyboard user would. With a file name it saves a picture of the chart.

It does not replace a test with a real screen reader: see check 44 in
``docs/en/trying-it-out.md``. Needs a display, or ``QT_QPA_PLATFORM=offscreen``.
"""

import os
import sys
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QAccessible  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QTableView  # noqa: E402

from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402
from aexapp.ui.watchlist_model import WatchlistModel  # noqa: E402
from aexapp.watchlist import WatchlistEntry  # noqa: E402


def make_rows() -> list[PriceRow]:
    """Build 120 days of made-up prices that rise with a weekly wave.

    :returns: The rows, oldest first.
    """
    start = date(2026, 1, 1)
    rows = []
    for i in range(120):
        close = 50 + i * 0.3 + (i % 7)
        rows.append(PriceRow("DEMO.AS", start + timedelta(days=i), close, close + 1, close - 1,
                             close, close, 5000 + i))
    return rows


def name_of(widget) -> str:
    """Return the name a screen reader reads for a widget.

    :param widget: Any widget.
    :returns: Its accessible name.
    """
    return QAccessible.queryAccessibleInterface(widget).text(QAccessible.Text.Name)


def main() -> None:
    """Print what assistive technology reads."""
    app = QApplication.instance() or QApplication([])
    entries = [
        WatchlistEntry("UP.AS", "Rising Co", 12.0, 1.5, date(2026, 5, 1), (10.0, 11.0, 12.0)),
        WatchlistEntry("DOWN.AS", "Falling Co", 8.0, -2.0, date(2026, 5, 1), (10.0, 9.0, 8.0)),
        WatchlistEntry("NONE.AS", "New Co", None, None, None, ()),
    ]
    table = QTableView()
    table.setModel(WatchlistModel(entries))
    print("Watchlist, what is read for the Trend cell of each row:")
    for row in range(3):
        print("  ", table.model().data(table.model().index(row, 4), Qt.AccessibleTextRole))

    window = ChartWindow("DEMO.AS", "Demo Stock", make_rows())
    window.resize(1000, 640)
    window.show()
    print("\nChart, read when it gets the focus:\n  ", name_of(window.glw))
    print("Selected day:\n  ", name_of(window.readout))
    window.glw.setFocus()
    for label, key in (("Shift+Left", Qt.Key_Left), ("Shift+Left", Qt.Key_Left),
                       ("Shift+Right", Qt.Key_Right)):
        QTest.keyClick(window.glw, key, Qt.ShiftModifier)
        print(f"{label}:\n  ", name_of(window.readout))
    window.sma_check.setChecked(True)
    window.advanced_button.setChecked(True)
    window.rsi_check.setChecked(True)
    window.step_day(1)
    print("With the average and the RSI on:\n  ", name_of(window.readout))
    for _ in range(100):
        window.step_day(-1)
    left, right = window.price_plot.viewRange()[0]
    print(f"\nAfter 100 steps back the chart scrolled with the day: visible = "
          f"{left <= window.bars.x[window._bar_index] <= right}")
    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
        window.grab().save(str(path))
        print(f"Picture saved: {path}")
    window.close()
    app.processEvents()


if __name__ == "__main__":
    main()
