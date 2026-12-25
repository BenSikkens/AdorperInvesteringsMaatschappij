"""Demonstrate the Bollinger Bands over the candlestick chart (task 41).

Run from the project root::

    .venv/bin/python scripts/examples/bollinger_demo.py [SYMBOL] [picture.png]

Works without a display (Qt's offscreen platform) and without a network. Without
a symbol it charts made-up prices; with one (for example ``ASML.AS``) it charts
the closes stored in the app's database, so start the app once first. It ticks
the Bollinger box, prints the legend, the read-out for the last day and how many
days closed outside the bands, zooms to one month to show the bands stay, changes
the parameters to 50 days and 1.5 deviations the way the dialog does, and saves a
picture (default ``bollinger.png``).
"""

import math
import os
import sys
from datetime import date, timedelta

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import BollingerSetting  # noqa: E402
from aexapp.repository import PriceRepository, PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402


def made_up_rows() -> list[PriceRow]:
    """Build 400 days of invented prices: a slow rise with a wave and daily noise.

    :returns: Price rows for the symbol ``DEMO``.
    """
    rows = []
    for i in range(400):
        close = 100 + i * 0.1 + 12 * math.sin(i / 10) + 1.5 * math.sin(i * 2.3)
        rows.append(PriceRow("DEMO", date(2025, 6, 1) + timedelta(days=i),
                             close - 0.8, close + 1.5, close - 1.5, close, close, 1000 + i))
    return rows


def legend_text(window: ChartWindow) -> list[str]:
    """Return the names in the chart's legend.

    :param window: The chart window.
    :returns: For example ``["Bollinger 20, 2"]``.
    """
    return [label.text for _, label in window.legend.items]


def main(symbol: str | None, picture: str) -> int:
    """Draw the chart with the bands and print what is shown.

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
    print(f"Bands at start: {window.bollinger}, lines drawn: {len(window._band_items)}")

    window.band_check.setChecked(True)
    lines = window._band_lines
    print(f"Ticked Bollinger     -> legend {legend_text(window)}, "
          f"{len(window._band_items)} items (3 lines and the shaded area)")
    print(f"Read-out, last day:     {window.readout.text()}")
    close = window.bars.close
    above = int(np.sum(close > lines["upper"]))
    below = int(np.sum(close < lines["lower"]))
    print(f"Closes above the upper band: {above}; below the lower band: {below}")

    window.select_range("1M")
    print(f"After the 1M button  -> items still drawn: {len(window._band_items)}")

    window.set_bollinger(BollingerSetting(True, 50, 1.5))
    print(f"Set to 50 days, 1.5  -> legend {legend_text(window)}, "
          f"checkbox says '{window.band_check.text()}'")
    window.select_range("6M")
    QApplication.processEvents()
    window.grab().save(picture)
    print(f"Picture saved to {picture}")
    window.close()
    QApplication.processEvents()
    QApplication.sendPostedEvents(None, 0)
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    name = next((a for a in args if not a.endswith(".png")), None)
    target = next((a for a in args if a.endswith(".png")), "bollinger.png")
    raise SystemExit(main(name, target))
