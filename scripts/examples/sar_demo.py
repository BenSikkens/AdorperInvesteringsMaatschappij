"""Demonstrate the Parabolic SAR dots on the price chart (task 44).

Run from the project root::

    .venv/bin/python scripts/examples/sar_demo.py [PICTURE.png]

Works offline with made-up prices; it never touches your own data. A stock rises for 40
days, falls for 40 and rises again for 40. The script ticks "Parabolic SAR" (under "Advanced"),
prints how many dots sit below the price (uptrend) and above it (downtrend), the days on which
the trend flipped, the hover text of the flip days, checks one dot by hand with the formula,
changes the acceleration factor from 0.02 to 0.10 to show that the dots follow the price more
closely, and shows the saved choice and the folded button. With a file
name it saves a picture of the chart.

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

from aexapp.chartdata import SarSetting  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402

FIRST = date(2026, 8, 3)


def rows() -> list[PriceRow]:
    """Build 120 days: a rise, a fall and a rise again, with a small wobble."""
    out = []
    for i in range(120):
        base = 100 + (i if i < 40 else 80 - i if i < 80 else i - 80) * 1.0
        mid = base + math.sin(i * 1.3) * 1.2
        out.append(PriceRow("DEMO.AS", FIRST + timedelta(days=i), mid, mid + 1.5, mid - 1.5,
                            mid, mid, 1000))
    return out


def main(picture: Path | None) -> int:
    """Show the dots, the flips, a hand check and the effect of the factor.

    :param picture: Where to save a picture of the chart, or ``None``.
    :returns: Process exit code.
    """
    app = QApplication.instance() or QApplication(sys.argv[:1])
    window = ChartWindow("DEMO.AS", "Demo stock", rows())
    window.resize(1000, 650)
    window.show()
    window.set_advanced_open(True)
    window.select_range("Max")

    print(f"Dots at start: {len(window._sar_items)}")
    window.sar_check.setChecked(True)
    line = window._sar_line
    have = ~np.isnan(line.values)
    print(f"After ticking '{window.sar_check.text()}' (factor {window.sar.step}): "
          f"{int((have & line.up).sum())} dots below the price (uptrend), "
          f"{int((have & ~line.up).sum())} above it (downtrend)")
    flips = np.flatnonzero(line.flip).tolist()
    print(f"Trend flips on days {flips}")
    for day in flips[:2]:
        window.show_bar(day)
        text = window.readout.text()
        print(f"  day {day}: {text[text.index('SAR'):]}")
    bars = window.bars
    print(f"Flip dots are drawn as {window._sar_items[1].opts['symbol']!r} (diamond), size "
          f"{window._sar_items[1].opts['size']} against {window._sar_items[0].opts['size']}")

    # One dot by hand: day 5 of the first uptrend.
    sar, extreme, factor = bars.low[0], bars.high[0], 0.02
    for i in range(1, 6):
        sar = sar + factor * (extreme - sar)
        sar = min(sar, bars.low[i - 1], *([bars.low[i - 2]] if i >= 2 else []))
        if bars.high[i] > extreme:
            extreme, factor = bars.high[i], min(factor + 0.02, 0.20)
    print(f"Dot of day 5 by hand: {sar:.2f}  (chart: {line.values[5]:.2f})")

    gap = bars.low[8] - line.values[8]
    window.sar_step.setValue(0.10)
    closer = bars.low[8] - window._sar_line.values[8]
    print(f"Factor 0.10 (limit {window.sar_step.maximum():.2f}): the dot of day 8 is "
          f"{closer:.2f} below the low instead of {gap:.2f}, so it follows the price closer")
    window.set_sar(SarSetting(True, 0.02))
    print(f"Saved form: {window.indicator_settings.to_dict()['overlays']['sar']}")
    window.set_advanced_open(False)
    print(f"Folded: '{window.advanced_button.text()}'")
    window.set_advanced_open(True)
    if picture is not None:
        app.processEvents()
        window.grab().save(str(picture))
        print(f"Picture saved to {picture}")
    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
