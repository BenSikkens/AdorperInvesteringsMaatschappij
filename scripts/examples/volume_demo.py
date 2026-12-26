"""Demonstrate the volume average and spike marking (task 55).

Run from the project root::

    .venv/bin/python scripts/examples/volume_demo.py [PICTURE.png]

Works offline with made-up prices; it never touches your own data. A stock trades about
1,000 shares a day for 60 days, with one spike (4,500 on day 40), a busy day that is not a
spike (2,500 on day 55, less than twice the average) and a quiet one (300 on day 30). The
script prints the volume, the ratio to the 20-day average and the SPIKE marking for some days
as the hover line shows them, checks one average by hand, changes the period to 5 days and
shows that the average and the spikes move, and shows that an index (no volume) has no
average. With a file name it saves a picture of the chart.

Needs a display, or ``QT_QPA_PLATFORM=offscreen``.
"""

import os
import sys
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import volume_spikes  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402

FIRST = date(2026, 10, 1)


def rows(volumes: list[int]) -> list[PriceRow]:
    """Build daily rows with a gently rising price and the given volumes."""
    return [PriceRow("DEMO.AS", FIRST + timedelta(days=i), 50 + i * 0.1, 51 + i * 0.1,
                     49 + i * 0.1, 50.5 + i * 0.1, 50.5 + i * 0.1, v)
            for i, v in enumerate(volumes)]


def main(picture: Path | None) -> int:
    """Show the average, the spikes and the effect of the period.

    :param picture: Where to save a picture of the chart, or ``None``.
    :returns: Process exit code.
    """
    app = QApplication.instance() or QApplication(sys.argv[:1])
    volumes = [1000 + (i % 5) * 20 for i in range(60)]
    volumes[40], volumes[55], volumes[30] = 4500, 2500, 300
    window = ChartWindow("DEMO.AS", "Demo stock", rows(volumes))
    window.resize(1000, 600)
    window.show()
    window.select_range("Max")

    print(f"Volume average period: {window.volume.period} days (default)")
    for day in (10, 30, 40, 55):
        window.show_bar(day)
        text = window.readout.text()
        print(f"  day {day:>2}: {text[text.index('Vol'):]}")
    by_hand = np.mean(volumes[21:41])
    print(f"Average on day 40 by hand: {by_hand:.1f}  (chart: {window._volume_average[40]:.1f})")
    spikes = np.flatnonzero(volume_spikes(window.bars, window._volume_average))
    print(f"Spike days with 20 days: {spikes.tolist()}")

    window.volume_period.setValue(5)
    spikes = np.flatnonzero(volume_spikes(window.bars, window._volume_average))
    print(f"After setting the period to 5: spike days {spikes.tolist()}, average on day 40 "
          f"{window._volume_average[40]:.1f}")

    index = ChartWindow("^AEX", "AEX Index", rows([0] * 30))
    print(f"Index without volume: average drawn = {bool(index._volume_items)}, "
          f"period box enabled = {index.volume_period.isEnabled()}")
    if picture is not None:
        window.volume_period.setValue(20)
        app.processEvents()
        window.grab().save(str(picture))
        print(f"Picture saved to {picture}")
    window.close()
    index.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
