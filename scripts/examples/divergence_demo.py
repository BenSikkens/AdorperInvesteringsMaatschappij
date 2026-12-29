"""Demonstrate the price/RSI divergence marks on the price chart (task 56).

Run from the project root::

    .venv/bin/python scripts/examples/divergence_demo.py [PICTURE.png]

Works offline with made-up prices; it never touches your own data. The prices fall hard to
90, bounce, and then drift down to 89: a lower low in the price while the RSI makes a higher
low (bullish divergence). Later they rise hard to 110, dip, and creep up to 111: a higher
high with a lower RSI high (bearish divergence). The script finds both from the stored
closes and the RSI alone, ticks "Divergence" (under "Advanced"; the RSI panel stays off),
prints the hover text of the two marked days and of an ordinary day, shows that a look-back
of 10 bars finds nothing because the swings are 15 bars apart, and shows the saved choice
and the folded button. With a file name it saves a picture of the chart.

Needs a display, or ``QT_QPA_PLATFORM=offscreen``.
"""

import os
import sys
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import DivergenceSetting, RsiSetting, bar_divergences  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402

FIRST = date(2026, 8, 3)
RSI_PERIOD = 5


def closes() -> list[float]:
    """Build the closes: a bullish divergence, then the mirror image as a bearish one.

    :returns: The closing prices, oldest first.
    """
    down = ([100.0] * 10 + [100 - i * 2.5 for i in range(1, 5)]
            + [90 + i * 2.5 for i in range(1, 5)] + [100 - i * 1.0 for i in range(1, 12)]
            + [89 + i * 2.0 for i in range(1, 6)])
    up = [down[-1] + (200 - c) - 100 for c in down[10:]]
    return down + up


def rows() -> list[PriceRow]:
    """Build the daily rows around those closes.

    :returns: The rows, oldest first.
    """
    return [PriceRow("DEMO.AS", FIRST + timedelta(days=i), c, c + 0.6, c - 0.6, c, c, 1000)
            for i, c in enumerate(closes())]


def main(picture: Path | None) -> int:
    """Show the marks, their hover text, the effect of the look-back and the saved choice.

    :param picture: Where to save a picture of the chart, or ``None``.
    :returns: Process exit code.
    """
    app = QApplication.instance() or QApplication(sys.argv[:1])
    window = ChartWindow("DEMO.AS", "Demo stock", rows())
    window.resize(1000, 650)
    window.show()
    window.set_rsi(RsiSetting(False, RSI_PERIOD))
    window.set_advanced_open(True)
    window.select_range("Max")
    found = bar_divergences(window.bars, RSI_PERIOD, 20)
    print(f"Found from the stored closes and the RSI (no network): "
          f"{[(i, d.kind) for i, d in found.items()]}")
    print(f"Marks at start: {len(window._divergence_items)}; RSI panel on: {window.rsi.on}")
    window.div_check.setChecked(True)
    print(f"After ticking '{window.div_check.text()}' (look-back {window.divergence.lookback}): "
          f"{len(window._divergence_items)} items (a dashed line and a name per mark); "
          f"RSI panel still on: {window.rsi.on}")
    for day in (*found, 10):
        window.show_bar(day)
        text = window.readout.text()
        tail = text[text.index("Bullish" if "Bullish" in text else "Bearish"):] \
            if "divergence" in text else "(no divergence text)"
        print(f"  day {day}: {tail}")
    window.div_lookback.setValue(10)
    print(f"Look-back 10: {len(window._divergence_marks)} marks (the swings are 15 bars apart)")
    window.set_divergence(DivergenceSetting(True, 20))
    print(f"Saved form: {window.indicator_settings.to_dict()['overlays']['divergence']}")
    window.set_advanced_open(False)
    print(f"Folded: '{window.advanced_button.text()}'")
    window.set_advanced_open(True)
    if picture is not None:
        window.show_bar(min(found))
        app.processEvents()
        window.grab().save(str(picture))
        print(f"Picture saved to {picture}")
    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
