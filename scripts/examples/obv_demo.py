"""Demonstrate the On-Balance Volume panel (task 48).

Run from the project root::

    .venv/bin/python scripts/examples/obv_demo.py [PICTURE.png]

Works offline with made-up prices; it never touches your own data. A stock rises for 120 days
in a pattern of two up days and one down day. In the first 60 days the heavy trading is on the
up days, in the next 60 on the down days, so the price keeps climbing while the On-Balance
Volume turns down: the disagreement the panel exists to show. The script ticks "On-Balance
Volume" (under "Advanced"), checks the first days by hand against the rule (add the volume on
an up day, subtract it on a down day), prints the hover text, compares the price and the line
at the top of the line and at the end, shows that an index without volume gets an empty
panel, and shows the saved choice and the folded button. With a file name it saves a picture
of the chart.

Needs a display, or ``QT_QPA_PLATFORM=offscreen``.
"""

import os
import sys
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402

FIRST = date(2026, 6, 1)


def rows(with_volume: bool = True) -> list[PriceRow]:
    """Build 120 days of a rising price whose volume sides with the buyers, then the sellers.

    :param with_volume: ``False`` gives volume 0 on every day, like an index.
    :returns: The rows, oldest first.
    """
    out = []
    price = 100.0
    for i in range(120):
        down = i % 3 == 2
        price += -0.8 if down else 1.0
        heavy = down if i >= 60 else not down
        volume = (500_000 if heavy else 100_000) if with_volume else 0
        out.append(PriceRow("DEMO.AS", FIRST + timedelta(days=i), price, price + 0.5,
                            price - 0.5, price, price, volume))
    return out


def main(picture: Path | None) -> int:
    """Show the panel, a hand check, the disagreement with the price and the saved choice.

    :param picture: Where to save a picture of the chart, or ``None``.
    :returns: Process exit code.
    """
    app = QApplication.instance() or QApplication(sys.argv[:1])
    data = rows()
    window = ChartWindow("DEMO.AS", "Demo stock", data)
    window.resize(1000, 700)
    window.show()
    window.set_advanced_open(True)
    window.select_range("Max")
    print(f"OBV panel visible at start: {window.obv_plot.isVisible()}")
    window.obv_check.setChecked(True)
    print(f"After ticking '{window.obv_check.text()}': panel visible "
          f"{window.obv_plot.isVisible()}, one line drawn: {len(window._obv_items) == 1}, "
          f"left axis '{window.obv_plot.getAxis('left').labelText}'")
    line = window._obv_values
    total = 0
    by_hand = [0]
    for day in range(1, 7):
        sign = (data[day].close > data[day - 1].close) - (data[day].close < data[day - 1].close)
        total += sign * data[day].volume
        by_hand.append(total)
    print(f"First 7 days by hand: {by_hand}")
    print(f"First 7 days on the chart: {[int(v) for v in line[:7]]}")
    for day in (1, 2, 100):
        window.show_bar(day)
        text = window.readout.text()
        print(f"  day {day}: {text[text.index('OBV'):]}")
    peak = int(np.nanargmax(line))
    print(f"OBV peaks on day {peak}; the price is {data[peak].close:.1f} then and "
          f"{data[-1].close:.1f} on the last day ({data[-1].close - data[peak].close:+.1f}), "
          f"while the OBV went from {int(line[peak]):,} to {int(line[-1]):,}")
    app.processEvents()
    shared = np.allclose(window.obv_plot.viewRange()[0], window.price_plot.viewRange()[0])
    print(f"The panel shares the time axis: {shared}")
    window.set_obv(False)
    print(f"Unticked: panel visible {window.obv_plot.isVisible()}")
    window.set_obv(True)
    print(f"Saved form: {window.indicator_settings.to_dict()['panels']['obv']}")
    window.set_advanced_open(False)
    print(f"Folded: '{window.advanced_button.text()}'")
    window.set_advanced_open(True)
    if picture is not None:
        window.show_bar(peak)
        app.processEvents()
        window.grab().save(str(picture))
        print(f"Picture saved to {picture}")
    window.close()
    window.deleteLater()
    app.processEvents()

    index = ChartWindow("^DEMO", "Demo index", rows(with_volume=False))
    index.set_obv(True)
    print(f"An index without volume: nothing drawn {index._obv_items == []}, "
          f"axis '{index.obv_plot.getAxis('left').labelText}'")
    index.close()
    index.deleteLater()
    app.processEvents()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
