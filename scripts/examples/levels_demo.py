"""Demonstrate support and resistance, pivot points and Fibonacci levels (task 51).

Run from the project root::

    .venv/bin/python scripts/examples/levels_demo.py [PICTURE.png]

Works offline with made-up prices; it never touches your own data. A stock swings between
about 90 and 110 for 150 days. The script ticks "Support and resistance", "Pivot points" and
"Fibonacci" (under "Advanced") one at a time and prints the lines each one draws with their
labels, checks the pivot points and the Fibonacci levels by hand from the formulas, chooses
the days of the swing, shows that each kind can be switched off alone, shows the sentence a
screen reader gets, and shows the saved choice and the folded button. With a file name it
saves a picture of the chart.

Needs a display, or ``QT_QPA_PLATFORM=offscreen``.
"""

import math
import os
import sys
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import FibonacciSetting  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402

FIRST = date(2026, 1, 5)


def rows() -> list[PriceRow]:
    """Build 150 days of a price that swings between about 90 and 110.

    :returns: The rows, oldest first.
    """
    out = []
    for i in range(150):
        mid = 100 + 10 * math.sin(i / 6) + 0.6 * math.sin(i * 1.7)
        out.append(PriceRow("DEMO.AS", FIRST + timedelta(days=i), mid, mid + 0.8, mid - 0.8,
                            mid, mid, 1000))
    return out


def labels(items: list) -> list[str]:
    """Return the labels of level lines.

    :param items: Lines from the chart window.
    :returns: Their label texts, highest price first.
    """
    ordered = sorted(items, key=lambda line: -line.value())
    return [line.label.textItem.toPlainText() for line in ordered]


def main(picture: Path | None) -> int:
    """Show the three kinds of level, the hand checks and the saved choice.

    :param picture: Where to save a picture of the chart, or ``None``.
    :returns: Process exit code.
    """
    app = QApplication.instance() or QApplication(sys.argv[:1])
    data = rows()
    window = ChartWindow("DEMO.AS", "Demo stock", data)
    window.resize(1000, 650)
    window.show()
    window.set_advanced_open(True)
    window.select_range("Max")
    print(f"Lines at start: {len(window._support_items + window._pivot_items + window._fib_items)}")

    window.support_check.setChecked(True)
    print(f"Support and resistance ({len(window._support_items)} lines): "
          f"{labels(window._support_items)}")
    window.pivot_check.setChecked(True)
    last = data[-1]
    pp = (last.high + last.low + last.close) / 3
    print(f"Pivot points ({len(window._pivot_items)} lines): {labels(window._pivot_items)}")
    print(f"  by hand from the last day (H {last.high:.2f} L {last.low:.2f} C {last.close:.2f}): "
          f"PP {pp:.2f}, R1 {2 * pp - last.low:.2f}, S1 {2 * pp - last.high:.2f}, "
          f"R2 {pp + last.high - last.low:.2f}, S2 {pp - last.high + last.low:.2f}")
    window.fib_check.setChecked(True)
    print(f"Fibonacci, latest 120 days ({len(window._fib_items)} lines): "
          f"{labels(window._fib_items)}")
    swing = window._fib_swing
    span = swing.high - swing.low
    direction = "fall" if swing.high_index < swing.low_index else "rise"
    base = swing.low if direction == "fall" else swing.high
    sign = 1 if direction == "fall" else -1
    print(f"  swing high {swing.high:.2f} (day {swing.high_index}), low {swing.low:.2f} "
          f"(day {swing.low_index}), a {direction}; by hand "
          f"{[round(base + sign * r * span, 2) for r in (0.382, 0.5, 0.618)]}")

    window.set_fibonacci(FibonacciSetting(True, FIRST + timedelta(days=20),
                                          FIRST + timedelta(days=60)))
    chosen = window._fib_swing
    print(f"Swing chosen by hand (days 20 to 60): high {chosen.high:.2f} on day "
          f"{chosen.high_index}, low {chosen.low:.2f} on day {chosen.low_index}: "
          f"{labels(window._fib_items)}")
    window.support_check.setChecked(False)
    print(f"Support unticked: {len(window._support_items)} support lines, "
          f"{len(window._pivot_items)} pivot lines, {len(window._fib_items)} Fibonacci lines")
    window.support_check.setChecked(True)
    print(f"Screen reader: {window.glw.accessibleDescription()[-170:]}")
    print(f"Saved form: {window.indicator_settings.to_dict()['overlays']['fibonacci']}")
    window.set_advanced_open(False)
    print(f"Folded: '{window.advanced_button.text()}'")
    window.set_advanced_open(True)
    if picture is not None:
        window.set_fibonacci(FibonacciSetting(True))
        app.processEvents()
        window.grab().save(str(picture))
        print(f"Picture saved to {picture}")
    window.close()
    window.deleteLater()
    app.processEvents()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
