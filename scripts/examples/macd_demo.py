"""Demonstrate the MACD panel under the candlestick chart (task 42).

Run from the project root::

    .venv/bin/python scripts/examples/macd_demo.py [SYMBOL] [picture.png]

Works without a display (Qt's offscreen platform) and without a network. Without
a symbol it charts made-up prices; with one (for example ``ASML.AS``) it charts
the closes stored in the app's database, so start the app first. It ticks the MACD
box, prints the legend, the read-out for the last day and the days the MACD line
crossed the signal line, zooms to one month to show the panel follows the price
chart, switches the RSI panel on as well, changes the periods to 5/35/5 the way the
dialog does, and saves a picture (default ``macd.png``).
"""

import math
import os
import sys
from datetime import date, timedelta

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import MacdSetting, RsiSetting  # noqa: E402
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
    """Return the names in the MACD panel's legend.

    :param window: The chart window.
    :returns: For example ``["MACD 12/26", "Signal 9"]``.
    """
    return [label.text for _, label in window.macd_legend.items]


def main(symbol: str | None, picture: str) -> int:
    """Draw the chart with the MACD panel and print what is shown.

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
    window.resize(1000, 800)
    window.show()
    print(f"MACD at start: {window.macd}, panel shown: {window.macd_plot.isVisible()}")

    window.macd_check.setChecked(True)
    print(f"Ticked MACD          -> panel shown: {window.macd_plot.isVisible()}, "
          f"legend {legend_text(window)}")
    print(f"Read-out, last day:     {window.readout.text()}")
    hist = window._macd_lines["histogram"]
    signs = np.sign(hist[~np.isnan(hist)])
    crossings = int(np.sum(signs[1:] != signs[:-1]))
    print(f"MACD crossed the signal line {crossings} times in {len(signs)} days")

    window.select_range("1M")
    QApplication.processEvents()  # let the linked panel catch up
    same = np.allclose(window.macd_plot.viewRange()[0], window.price_plot.viewRange()[0])
    print(f"After the 1M button  -> MACD x-range == price x-range: {same}")

    window.set_rsi(RsiSetting(True))
    print(f"RSI switched on too  -> dates under: "
          f"{'MACD' if window.macd_plot.getAxis('bottom').isVisible() else 'other panel'}")

    window.set_macd(MacdSetting(True, 5, 35, 5))
    print(f"Set to 5/35/5        -> legend {legend_text(window)}, "
          f"checkbox says '{window.macd_check.text()}'")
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
    target = next((a for a in args if a.endswith(".png")), "macd.png")
    raise SystemExit(main(name, target))
