"""Demonstrate the ATR volatility panel (task 45).

Run from the project root::

    .venv/bin/python scripts/examples/atr_demo.py [PICTURE.png]

Works offline with made-up prices; it never touches your own data. A stock moves about 1
euro a day (high minus low) for 40 days, then 4 euros a day for 20 days, with one gap on day
50 (it opens 6 euros above the previous close). The script ticks the ATR box, prints the
value in the hover line for some days and the label on the panel, checks one value by hand
(the first ATR is the plain mean of the first 14 true ranges), shows that a gap counts in the
true range, and changes the period to 5 days to show that the line follows the swings
faster. With a file name it saves a picture of the chart.

Needs a display, or ``QT_QPA_PLATFORM=offscreen``.
"""

import os
import sys
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import AtrSetting  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402

FIRST = date(2026, 10, 1)


def rows() -> list[PriceRow]:
    """Build 60 days: calm, then wide swings, with a gap on day 50."""
    out = []
    for i in range(60):
        spread = 1.0 if i < 40 else 4.0
        close = 50.0 + i * 0.1 + (6.0 if i >= 50 else 0.0)
        out.append(PriceRow("DEMO.AS", FIRST + timedelta(days=i), close, close + spread / 2,
                            close - spread / 2, close, close, 1000))
    return out


def main(picture: Path | None) -> int:
    """Show the panel, the hover text, a hand check, the gap and the period.

    :param picture: Where to save a picture of the chart, or ``None``.
    :returns: Process exit code.
    """
    app = QApplication.instance() or QApplication(sys.argv[:1])
    window = ChartWindow("DEMO.AS", "Demo stock", rows())
    window.resize(1000, 700)
    window.show()
    window.set_advanced_open(True)
    window.select_range("Max")

    print(f"ATR panel at start: {'shown' if window.atr_plot.isVisible() else 'hidden'}")
    window.atr_check.setChecked(True)
    print(f"After ticking '{window.atr_check.text()}': panel "
          f"{'shown' if window.atr_plot.isVisible() else 'hidden'}, legend label "
          f"'{window.atr_legend.items[0][1].text}'")
    for day in (5, 13, 30, 45, 50, 59):
        window.show_bar(day)
        text = window.readout.text()
        print(f"  day {day:>2}: {text[text.index('ATR'):]}")

    bars = window.bars
    ranges = [bars.high[0] - bars.low[0]] + [
        max(bars.high[i] - bars.low[i], abs(bars.high[i] - bars.close[i - 1]),
            abs(bars.low[i] - bars.close[i - 1])) for i in range(1, 14)]
    print(f"First ATR by hand: {sum(ranges) / 14:.2f}  (chart, day 13: "
          f"{window._atr_values[13]:.2f})")
    print(f"Day 50 gap: high - low is {bars.high[50] - bars.low[50]:.1f}, true range is "
          f"{bars.high[50] - bars.close[49]:.1f}; ATR rises from {window._atr_values[49]:.2f} "
          f"to {window._atr_values[50]:.2f}")

    window.atr_period.setValue(5)
    print(f"With period 5: label '{window.atr_check.text()}', ATR on day 45 "
          f"{window._atr_values[45]:.2f}, button '{window.advanced_button.text()}'")
    window.set_advanced_open(False)
    print(f"Folded: '{window.advanced_button.text()}'")
    window.set_atr(AtrSetting(True, 14))
    window.set_advanced_open(True)
    if picture is not None:
        app.processEvents()
        window.grab().save(str(picture))
        print(f"Picture saved to {picture}")
    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
