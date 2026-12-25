"""Demonstrate the moving average overlays on the candlestick chart (task 39).

Run from the project root::

    .venv/bin/python scripts/examples/overlays_demo.py [SYMBOL] [picture.png]

Works without a display (Qt's offscreen platform) and without a network. Without
a symbol it charts made-up prices; with one (for example ``ASML.AS``) it charts
the closes stored in the app's database, so start the app once first. It turns
on SMA 20 and EMA 50, prints the legend and the read-out line for the last day,
zooms to one month to show that the lines stay, changes the SMA period to 10 the
way the dialog does, and saves a picture (default ``overlays.png``).
"""

import math
import os
import sys
from datetime import date, timedelta

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import Overlays  # noqa: E402
from aexapp.repository import PriceRepository, PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402


def made_up_rows() -> list[PriceRow]:
    """Build 400 days of invented prices: a slow rise with a wave and daily noise.

    :returns: Price rows for the symbol ``DEMO``.
    """
    rows = []
    for i in range(400):
        close = 100 + i * 0.1 + 6 * math.sin(i / 10) + 1.5 * math.sin(i * 2.3)
        rows.append(PriceRow("DEMO", date(2025, 6, 1) + timedelta(days=i),
                             close - 0.8, close + 1.5, close - 1.5, close, close, 1000 + i))
    return rows


def legend_text(window: ChartWindow) -> list[str]:
    """Return the names in the chart's legend.

    :param window: The chart window.
    :returns: For example ``["SMA 20", "EMA 50"]``.
    """
    return [label.text for _, label in window.legend.items]


def main(symbol: str | None, picture: str) -> int:
    """Draw the chart with overlays and print what is shown.

    :param symbol: Ticker from the app's database, or ``None`` for made-up prices.
    :param picture: PNG file to write.
    :returns: Process exit code.
    """
    _app = QApplication(sys.argv[:1])
    if symbol:
        repo = PriceRepository()
        rows = repo.get_prices([symbol])
        repo.close()
        if not rows:
            print(f"No stored prices for {symbol}; start the app first.")
            return 1
    else:
        rows = made_up_rows()
    window = ChartWindow(symbol or "DEMO", symbol or "Made-up prices", rows)
    window.resize(1000, 620)
    window.show()
    print(f"Moving averages at start: {window.overlays}")

    window.sma_check.setChecked(True)
    window.ema_check.setChecked(True)
    print(f"Ticked SMA and EMA   -> legend {legend_text(window)}")
    print(f"Read-out, last day:     {window.readout.text()}")

    window.select_range("1M")
    print(f"After the 1M button  -> legend {legend_text(window)} (lines still there)")

    window.set_overlays(Overlays(sma=True, sma_period=10, ema=True, ema_period=50))
    print(f"SMA period set to 10 -> legend {legend_text(window)}, "
          f"checkbox says '{window.sma_check.text()}'")
    window.select_range("6M")
    window.grab().save(picture)
    print(f"Picture saved to {picture}")
    window.close()
    QApplication.processEvents()
    QApplication.sendPostedEvents(None, 0)
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    name = next((a for a in args if not a.endswith(".png")), None)
    target = next((a for a in args if a.endswith(".png")), "overlays.png")
    raise SystemExit(main(name, target))
