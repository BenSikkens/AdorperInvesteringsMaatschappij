"""Demonstrate the candlestick pattern marks (task 53).

Run from the project root::

    .venv/bin/python scripts/examples/patterns_demo.py [PICTURE.png]

Works offline with made-up prices; it never touches your own data. The script builds a price
that falls, rises and falls again, with one example of each pattern put in by hand: a hammer
after a fall, a bullish engulfing day, a doji, a hanging man and a shooting star after a rise,
and a bearish engulfing day. It prints what is found from the stored bars alone, ticks
"Candlestick patterns" (under "Advanced") and counts the marks drawn (green triangles below
the candle, orange ones above it, grey diamonds for a doji), prints the hover text of each
pattern and of a day without one, checks the proportions of the hammer by hand against the
rule, shows the saved choice and the folded button. With a file name it saves a picture.

Needs a display, or ``QT_QPA_PLATFORM=offscreen``.
"""

import os
import sys
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import Bars, bar_patterns  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402

FIRST = date(2026, 3, 2)


def build() -> list[tuple[float, float, float, float]]:
    """Build the candles ``(open, high, low, close)``: moves with one of each pattern.

    :returns: The candles, oldest first.
    """
    candles: list[tuple[float, float, float, float]] = []
    level = 110.0

    def solid(step: float) -> None:
        """Add an ordinary day that moves ``step`` from the last close."""
        nonlocal level
        candles.append((level, max(level, level + step) + 0.15, min(level, level + step) - 0.15,
                        level + step))
        level += step

    def shape(open_to_close: float, upper: float, lower: float) -> None:
        """Add a candle with the given body and shadows, starting at the last close."""
        nonlocal level
        close = level + open_to_close
        candles.append((level, max(level, close) + upper, min(level, close) - lower, close))
        level = close

    for _ in range(8):
        solid(-1.0)
    shape(0.4, 0.1, 1.6)            # hammer after a fall
    solid(1.5)                       # the price turns up
    solid(-1.0)                      # a falling day ...
    candles.append((level - 0.1, level + 1.6, level - 1.2, level + 1.3))  # ... bullish engulfing
    level += 1.3
    for _ in range(6):
        solid(1.0)
    shape(0.05, 1.0, 1.0)           # doji
    solid(1.0)
    shape(0.4, 0.1, 1.6)            # hanging man after a rise
    solid(1.0)
    shape(0.4, 1.6, 0.1)            # shooting star after a rise
    solid(1.0)                       # a rising day ...
    candles.append((level + 0.1, level + 0.4, level - 1.5, level - 1.4))  # ... bearish engulfing
    level -= 1.4
    for _ in range(6):
        solid(-1.0)
    return candles


def main(picture: Path | None) -> int:
    """Show the patterns found, the marks, the hover texts, a hand check and the saved choice.

    :param picture: Where to save a picture of the chart, or ``None``.
    :returns: Process exit code.
    """
    app = QApplication.instance() or QApplication(sys.argv[:1])
    candles = build()
    data = [PriceRow("DEMO.AS", FIRST + timedelta(days=i), o, h, low, c, c, 1000)
            for i, (o, h, low, c) in enumerate(candles)]
    found = bar_patterns(Bars.from_rows(data))
    print(f"Found from the stored bars alone: "
          f"{[(i, p.name) for i, p in sorted(found.items())]}")
    window = ChartWindow("DEMO.AS", "Demo stock", data)
    window.resize(1000, 650)
    window.show()
    window.set_advanced_open(True)
    window.select_range("Max")
    print(f"Marks before ticking: {len(window._pattern_items)}")
    window.pattern_check.setChecked(True)
    print(f"After ticking '{window.pattern_check.text()}': {len(window._pattern_items)} marker "
          f"groups, {sum(len(g.getData()[0]) for g in window._pattern_items)} marks")
    for i, p in sorted(found.items()):
        window.show_bar(i)
        text = window.readout.text()
        print(f"  day {i}: {text[text.index(p.name) - 2:]}")
    window.show_bar(3)
    print(f"  day 3 (no pattern): ends with {window.readout.text()[-22:]!r}")
    hammer = next(i for i, p in found.items() if p.kind == "hammer")
    o, h, low, c = candles[hammer]
    print(f"Hammer on day {hammer} by hand: body {abs(c - o):.2f} of a range of {h - low:.2f} "
          f"({abs(c - o) / (h - low):.0%}, at most 33%), lower shadow {min(o, c) - low:.2f} "
          f"(at least twice the body), upper shadow {h - max(o, c):.2f} (at most the body)")
    print(f"Saved form: {window.indicator_settings.to_dict()['overlays']['patterns']}")
    window.set_advanced_open(False)
    print(f"Folded: '{window.advanced_button.text()}'")
    window.set_advanced_open(True)
    if picture is not None:
        window.show_bar(hammer)
        app.processEvents()
        window.grab().save(str(picture))
        print(f"Picture saved to {picture}")
    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
