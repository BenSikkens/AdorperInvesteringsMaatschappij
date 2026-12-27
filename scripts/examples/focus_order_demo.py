"""Demonstrate the Tab order and the visible focus of the windows (task 60).

Run from the project root::

    .venv/bin/python scripts/examples/focus_order_demo.py [PICTURE.png]

Works offline with made-up prices; it never touches your own data. The script opens the main
window and presses the Tab key through it, then opens a chart and a comparison and does the
same, printing each control it lands on and whether the control looked different with the
focus (a visible focus mark). It then shows that opening a chart puts the focus on the chart,
and that closing it gives the focus back to the control that opened it. With a file name it
saves a picture of the chart window with the focus on the chart, so the blue frame is visible.

Needs a display, or ``QT_QPA_PLATFORM=offscreen``.
"""

import os
import sys
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.focus_order import tab_stops  # noqa: E402
from aexapp.ui.main_window import MainWindow  # noqa: E402
from aexapp.watchlist import WatchlistEntry  # noqa: E402


def make_rows(symbol: str) -> list[PriceRow]:
    """Build 200 days of made-up prices.

    :param symbol: Ticker for the rows.
    :returns: The rows, oldest first.
    """
    start = date(2026, 1, 1)
    return [PriceRow(symbol, start + timedelta(days=i), 50 + i / 10, 51 + i / 10, 49 + i / 10,
                     50 + i / 10, 50 + i / 10, 1000 + i) for i in range(200)]


def label(widget: QWidget) -> str:
    """Name a control the way a person would.

    :param widget: Any control.
    :returns: Its text, or its class name when it has none.
    """
    text = widget.text() if hasattr(widget, "text") else ""
    if not text and hasattr(widget, "value"):
        text = str(widget.value())
    return f"{type(widget).__name__} {text}".strip()


def pixels(widget: QWidget) -> bytes:
    """Render a widget to bytes.

    :param widget: A shown widget.
    :returns: The raw pixels.
    """
    return bytes(widget.grab().toImage().constBits())


def tab_through(window: QWidget, first: QWidget) -> None:
    """Press Tab through a window, printing every stop.

    :param window: A shown window.
    :param first: The control to start from.
    """
    QTest.qWaitForWindowActive(window)
    first.setFocus(Qt.MouseFocusReason)
    app = QApplication.instance()
    app.processEvents()
    print(f"  start: {label(first)}")
    for control in tab_stops(first)[1:]:
        before = pixels(control)
        QTest.keyClick(QApplication.focusWidget(), Qt.Key_Tab)
        app.processEvents()
        seen = "focus mark visible" if pixels(control) != before else "NO FOCUS MARK"
        print(f"  Tab -> {label(control)}  ({seen})")


def main() -> None:
    """Tab through the windows and print what happens."""
    app = QApplication.instance() or QApplication([])
    entries = [WatchlistEntry("^AEX", "AEX Index", 900.0, 0.3, date(2026, 7, 18)),
               WatchlistEntry("A.AS", "Alpha", 60.0, 1.2, date(2026, 7, 18)),
               WatchlistEntry("B.AS", "Beta", 20.0, -0.8, date(2026, 7, 18))]
    window = MainWindow(lambda: entries, load_prices=make_rows)
    window.reload()
    window.show()
    window.compare_button.setEnabled(True)
    print("Main window:")
    tab_through(window, window.table)

    window.table.setFocus()
    window._open_chart(window.proxy.index(1, 0))
    chart = window.charts[-1]
    app.processEvents()
    print(f"\nOpened a chart; focus is on: {label(chart.focusWidget())}")
    chart.set_advanced_open(True)
    print("Chart window:")
    tab_through(chart, chart.glw)
    if len(sys.argv) > 1:
        chart.glw.setFocus(Qt.TabFocusReason)
        app.processEvents()
        path = Path(sys.argv[1])
        chart.grab().save(str(path))
        print(f"  picture saved: {path}")
    chart.close()
    app.processEvents()
    app.sendPostedEvents(None, 0)
    print(f"\nClosed the chart; focus is back on: {label(window.focusWidget())}")

    window.table.selectAll()
    window._open_compare()
    compare = window.charts[-1]
    print("\nComparison window:")
    tab_through(compare, compare.rs_check)
    compare.close()
    app.processEvents()
    app.sendPostedEvents(None, 0)
    window.close()


if __name__ == "__main__":
    main()
