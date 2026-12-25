"""Demonstrate the RSI panel under the candlestick chart (task 40).

Run from the project root::

    .venv/bin/python scripts/examples/rsi_demo.py [SYMBOL] [picture.png]

Works without a display (Qt's offscreen platform) and without a network. Without
a symbol it charts made-up prices; with one (for example ``ASML.AS``) it charts
the closes stored in the app's database, so start the app once first. It ticks
the RSI box, prints the panel state, the reference lines and the read-out for the
last day, zooms to one month to show the panel follows the price chart, changes
the period to 7, and saves a picture (default ``rsi.png``).
"""

import math
import os
import sys
from datetime import date, timedelta

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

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


def main(symbol: str | None, picture: str) -> int:
    """Draw the chart with the RSI panel and print what is shown.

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
    window.resize(1000, 760)
    window.show()
    print(f"RSI panel at start: {window.rsi}, panel shown: {window.rsi_plot.isVisible()}")

    window.rsi_check.setChecked(True)
    values = window._rsi_values
    print(f"Ticked RSI           -> panel shown: {window.rsi_plot.isVisible()}, "
          f"label '{window.rsi_check.text()}', "
          f"range {np.nanmin(values):.1f} to {np.nanmax(values):.1f}")
    print(f"Read-out, last day:     {window.readout.text()}")
    days_over = int(np.sum(values > 70))
    days_under = int(np.sum(values < 30))
    print(f"Days above 70 (overbought): {days_over}; below 30 (oversold): {days_under}")

    window.select_range("1M")
    QApplication.processEvents()  # let the linked panel catch up
    same = np.allclose(window.rsi_plot.viewRange()[0], window.price_plot.viewRange()[0])
    print(f"After the 1M button  -> RSI x-range == price x-range: {same}")

    window.rsi_period.setValue(7)
    print(f"Period set to 7      -> label '{window.rsi_check.text()}', "
          f"first value at day {int(np.argmax(~np.isnan(window._rsi_values))) + 1}")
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
    target = next((a for a in args if a.endswith(".png")), "rsi.png")
    raise SystemExit(main(name, target))
