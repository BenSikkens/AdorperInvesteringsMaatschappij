"""Demonstrate the Stochastic Oscillator panel (task 47).

Run from the project root::

    .venv/bin/python scripts/examples/stochastic_demo.py [PICTURE.png]

Works offline with made-up prices; it never touches your own data. A stock swings up and down
in waves for 140 days. The script ticks "Stochastic 14/3/3" (under "Advanced"), prints the
legend labels with the latest values, the hover text of a day near a top and of a day near a
bottom (it says overbought or oversold), checks the first %K by hand from the formula, shows
the dashed lines at 20 and 80, changes the periods through the dialog's setting to show the
first value arriving earlier, and shows the saved choice and the folded button. With a file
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

from aexapp.chartdata import StochasticSetting  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402

FIRST = date(2026, 6, 1)


def rows() -> list[PriceRow]:
    """Build 140 days of a price that swings in waves around a slow rise.

    :returns: The rows, oldest first.
    """
    out = []
    for i in range(140):
        mid = 100 + i * 0.05 + 6 * math.sin(i / 5) + math.sin(i * 1.9) * 0.8
        out.append(PriceRow("DEMO.AS", FIRST + timedelta(days=i), mid, mid + 1.0, mid - 1.0,
                            mid, mid, 1000))
    return out


def first_index(values: np.ndarray) -> int:
    """Return the index of the first value that is not nan.

    :param values: A line from the panel.
    :returns: The index.
    """
    return int(np.argmax(~np.isnan(values)))


def main(picture: Path | None) -> int:
    """Show the panel, the hover text in two zones, a hand check and the saved choice.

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
    print(f"Stochastic panel visible at start: {window.stoch_plot.isVisible()}")
    window.stoch_check.setChecked(True)
    print(f"After ticking '{window.stoch_check.text()}': panel visible "
          f"{window.stoch_plot.isVisible()}, legend "
          f"{[t.text for _, t in window.stoch_legend.items]}")
    k = window._stoch_lines["k"]
    top = int(np.nanargmax(np.where(np.arange(len(k)) < 100, k, np.nan)))
    bottom = int(np.nanargmin(np.where(np.arange(len(k)) < 100, k, np.nan)))
    for day, what in ((top, "near a top"), (bottom, "near a bottom")):
        window.show_bar(day)
        text = window.readout.text()
        print(f"  day {day} ({what}): {text[text.index('Stochastic'):]}")
    first = first_index(k)
    setting = window.stochastic
    raw = []
    for day in range(first - setting.smooth + 1, first + 1):
        high = max(r.high for r in data[day - setting.k + 1:day + 1])
        low = min(r.low for r in data[day - setting.k + 1:day + 1])
        raw.append(100 * (data[day].close - low) / (high - low))
    print(f"First %K is on day {first} (k + smooth - 2): {sum(raw) / len(raw):.2f} by hand, "
          f"{k[first]:.2f} on the chart; the first %D is on day "
          f"{first_index(window._stoch_lines['d'])} (two days later)")
    levels = sorted(item.value() for item in window.stoch_plot.items
                    if type(item).__name__ == "InfiniteLine")
    print(f"Reference lines at {levels[0]:g} (oversold) and {levels[1]:g} (overbought)")
    window.set_stochastic(StochasticSetting(True, 5, 3, 1))
    print(f"Periods 5/3/1: label '{window.stochastic.label}', first %K on day "
          f"{first_index(window._stoch_lines['k'])}")
    window.set_stochastic(StochasticSetting(True))
    print(f"Saved form: {window.indicator_settings.to_dict()['panels']['stochastic']}")
    window.set_advanced_open(False)
    print(f"Folded: '{window.advanced_button.text()}'")
    window.set_advanced_open(True)
    if picture is not None:
        window.show_bar(top)
        app.processEvents()
        window.grab().save(str(picture))
        print(f"Picture saved to {picture}")
    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
