"""Demonstrate linked time axes between chart windows (task 19).

Run from the project root::

    .venv/bin/python scripts/examples/linked_charts_demo.py [prefix]

Works offline and without a display, on stand-in prices (not real data). It opens
two charts from the watchlist, zooms the first one in code the way a mouse wheel
would, and prints the time range of both windows with linking on, then off, then
on again. It also saves a picture of each window (``prefix-1.png`` and
``prefix-2.png``, default prefix ``linked``).
"""

import os
import sys
from datetime import UTC, date, datetime, timedelta

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.main_window import MainWindow  # noqa: E402
from aexapp.watchlist import WatchlistEntry  # noqa: E402


def rows(symbol: str, base: float) -> list[PriceRow]:
    """Build 400 stand-in daily rows for ``symbol``.

    :param symbol: Ticker.
    :param base: Starting price.
    :returns: Rows oldest first.
    """
    start = date(2025, 11, 1)
    return [
        PriceRow(symbol, start + timedelta(days=i), base + i * 0.1, base + i * 0.1 + 2,
                 base + i * 0.1 - 2, base + i * 0.1 + (i % 7) - 3, base + i * 0.1, 1000)
        for i in range(400)
    ]


def span(window) -> str:
    """Describe the visible time range of a chart window as two dates.

    :param window: A chart window.
    :returns: For example ``"2026-03-01 .. 2026-04-01"``.
    """
    left, right = window.time_plot.viewRange()[0]
    day = lambda t: datetime.fromtimestamp(t, UTC).date().isoformat()  # noqa: E731
    return f"{day(left)} .. {day(right)}"


def main(prefix: str) -> None:
    """Open two charts, zoom one and print both ranges for each linking state.

    :param prefix: Start of the picture file names.
    """
    _app = QApplication(sys.argv[:1])
    entries = [WatchlistEntry("A.AS", "Alpha", 1.0, 0.0, date(2026, 12, 5)),
               WatchlistEntry("B.AS", "Beta", 1.0, 0.0, date(2026, 12, 5))]
    prices = {"A.AS": rows("A.AS", 50), "B.AS": rows("B.AS", 120)}
    window = MainWindow(lambda: entries, load_prices=lambda symbol: prices[symbol])
    window.show()
    window.reload()
    window.table.doubleClicked.emit(window.proxy.index(0, 0))
    window.table.doubleClicked.emit(window.proxy.index(1, 0))
    one, two = window.charts
    print(f"Opened {one.windowTitle()} and {two.windowTitle()}; "
          f"'Link time axes' is {'on' if window.link_box.isChecked() else 'off'}")

    def zoom(label: str, first: int) -> None:
        one.show_range(one.bars.x[first], one.bars.x[first + 30])
        print(f"{label:<28} Alpha {span(one)}   Beta {span(two)}")

    zoom("linking on, zoom Alpha:", 120)
    window.link_box.setChecked(False)
    zoom("linking off, zoom Alpha:", 250)
    window.link_box.setChecked(True)
    print(f"{'linking on again:':<28} Alpha {span(one)}   Beta {span(two)}")
    for number, chart in enumerate((one, two), start=1):
        chart.resize(700, 420)
        chart.grab().save(f"{prefix}-{number}.png")
    print(f"Pictures saved as {prefix}-1.png and {prefix}-2.png")
    for chart in (one, two):  # close cleanly, or pyqtgraph complains while Python exits
        chart.close()
    window.close()
    QApplication.processEvents()
    QApplication.sendPostedEvents(None, 0)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "linked")
