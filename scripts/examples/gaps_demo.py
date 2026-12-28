"""Demonstrate the opening gap marks on the price chart (task 54).

Run from the project root::

    .venv/bin/python scripts/examples/gaps_demo.py [PICTURE.png]

Works offline with made-up prices; it never touches your own data. A stock of 60 days has a
gap up on day 20 (+3.0%), a gap down on day 40 (-4.0%) and a day that opens exactly on the
previous high (no gap). The script finds the gaps from the stored bars alone, ticks "Opening
gaps" (under "Advanced"), prints how many boxes are drawn, the hover text of the gap days and of
a day without one, checks one size by hand, and shows the saved choice and the folded button.
With a file name it saves a picture of the chart.

Needs a display, or ``QT_QPA_PLATFORM=offscreen``.
"""

import math
import os
import sys
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import Bars, bar_gaps  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402

FIRST = date(2026, 8, 3)


def rows() -> list[PriceRow]:
    """Build 60 days of a gently moving price with two gaps and one touch.

    :returns: The rows, oldest first.
    """
    out = []
    previous_high = previous_low = None
    for i in range(60):
        mid = 100 + math.sin(i / 6) * 4 + (10 if i >= 20 else 0) - (14 if i >= 40 else 0)
        open_ = mid
        if i == 20:
            open_ = previous_high * 1.03  # gap up of 3%
        elif i == 40:
            open_ = previous_low * 0.96  # gap down of 4%
        elif i == 30:
            open_ = previous_high  # touches the previous high: not a gap
        high = max(open_, mid) + 1.0
        low = min(open_, mid) - 1.0
        out.append(PriceRow("DEMO.AS", FIRST + timedelta(days=i), open_, high, low, mid, mid,
                            1000))
        previous_high, previous_low = high, low
    return out


def main(picture: Path | None) -> int:
    """Show the gaps, their hover text, a hand check and the saved choice.

    :param picture: Where to save a picture of the chart, or ``None``.
    :returns: Process exit code.
    """
    app = QApplication.instance() or QApplication(sys.argv[:1])
    data = rows()
    found = bar_gaps(Bars.from_rows(data))
    print(f"Found in the stored bars (no network): {len(found)} gaps, on days {sorted(found)}")

    window = ChartWindow("DEMO.AS", "Demo stock", data)
    window.resize(1000, 650)
    window.show()
    window.set_advanced_open(True)
    window.select_range("Max")
    print(f"Boxes at start: {len(window._gap_items)}")
    window.gap_check.setChecked(True)
    print(f"After ticking '{window.gap_check.text()}': {len(window._gap_items)} box items "
          f"(one for gaps up, one for gaps down)")
    for day in (20, 40, 30):
        window.show_bar(day)
        text = window.readout.text()
        tail = text[text.index("Gap"):] if "Gap" in text else "(no gap text)"
        print(f"  day {day}: {tail}")
    up = found[20]
    by_hand = (data[20].open - data[19].high) / data[19].high * 100
    print(f"Gap of day 20 by hand: {by_hand:.2f}%  (chart: {up.percent:.2f}%)")
    print(f"Saved form: {window.indicator_settings.to_dict()['overlays']['gaps']}")
    window.set_advanced_open(False)
    print(f"Folded: '{window.advanced_button.text()}'")
    window.set_advanced_open(True)
    if picture is not None:
        window.show_bar(20)
        app.processEvents()
        window.grab().save(str(picture))
        print(f"Picture saved to {picture}")
    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
