"""Demonstrate the ADX trend strength panel (task 46).

Run from the project root::

    .venv/bin/python scripts/examples/adx_demo.py [PICTURE.png]

Works offline with made-up prices; it never touches your own data. A stock moves sideways for
50 days, rises steadily for 50 days and then moves sideways again for 40. The script ticks
"ADX 14" (under "Advanced"), prints the legend labels with the latest values, the ADX, +DI and
-DI of a sideways day and of a day in the rise (with the hover text that says weak or strong),
checks the +DI of the first day that has one by hand from the formula, shows that the panel
has a dashed line at 25, changes the period from 14 to 7 to show the first value arriving
earlier, and shows the saved choice and the folded button. With a file name it saves a picture
of the chart.

Needs a display, or ``QT_QPA_PLATFORM=offscreen``.
"""

import math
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


def rows() -> list[PriceRow]:
    """Build 140 days: sideways, a steady rise, sideways again.

    :returns: The rows, oldest first.
    """
    out = []
    level = 100.0
    for i in range(140):
        if 50 <= i < 100:
            level += 0.9
        mid = level + math.sin(i * 1.7) * 1.1
        out.append(PriceRow("DEMO.AS", FIRST + timedelta(days=i), mid, mid + 1.0, mid - 1.0,
                            mid, mid, 1000))
    return out


def main(picture: Path | None) -> int:
    """Show the panel, the values in two kinds of period, a hand check and the saved choice.

    :param picture: Where to save a picture of the chart, or ``None``.
    :returns: Process exit code.
    """
    app = QApplication.instance() or QApplication(sys.argv[:1])
    data = rows()
    window = ChartWindow("DEMO.AS", "Demo stock", data)
    window.resize(1000, 750)
    window.show()
    window.set_advanced_open(True)
    window.select_range("Max")
    print(f"ADX panel visible at start: {window.adx_plot.isVisible()}")
    window.adx_check.setChecked(True)
    print(f"After ticking '{window.adx_check.text()}': panel visible "
          f"{window.adx_plot.isVisible()}, legend {[t.text for _, t in window.adx_legend.items]}")
    for day, what in ((45, "sideways"), (95, "in the rise")):
        window.show_bar(day)
        text = window.readout.text()
        print(f"  day {day} ({what}): {text[text.index('ADX'):]}")
    lines = window._adx_lines
    first = int(np.argmax(~np.isnan(lines["plus"])))
    highs, lows = [r.high for r in data], [r.low for r in data]
    closes = [r.close for r in data]
    period = window.adx.period
    tr = up = down = 0.0
    for i in range(1, period + 1):
        move_up, move_down = highs[i] - highs[i - 1], lows[i - 1] - lows[i]
        up += move_up if move_up > move_down and move_up > 0 else 0.0
        down += move_down if move_down > move_up and move_down > 0 else 0.0
        tr += max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1]))
    print(f"First +DI is on day {first} (the period): {100 * up / tr:.2f} by hand, "
          f"{lines['plus'][first]:.2f} on the chart; the first ADX is on day "
          f"{int(np.argmax(~np.isnan(lines['adx'])))} (2 x period - 1)")
    levels = [item.value() for item in window.adx_plot.items
              if type(item).__name__ == "InfiniteLine"]
    print(f"Reference line at {levels[0]:g}: ADX above it is a strong trend")
    window.adx_period.setValue(7)
    print(f"Period 7: label '{window.adx.label}', first ADX on day "
          f"{int(np.argmax(~np.isnan(window._adx_lines['adx'])))}")
    window.adx_period.setValue(14)
    print(f"Saved form: {window.indicator_settings.to_dict()['panels']['adx']}")
    window.set_advanced_open(False)
    print(f"Folded: '{window.advanced_button.text()}'")
    window.set_advanced_open(True)
    if picture is not None:
        window.show_bar(95)
        app.processEvents()
        window.grab().save(str(picture))
        print(f"Picture saved to {picture}")
    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
