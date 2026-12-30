"""Show your own indicators: scripts that are read and refused, and their values.

Run from the project root::

    python scripts/examples/custom_indicator_demo.py [picture.png]

It works offline and touches none of your files.
"""

from __future__ import annotations

import os
import re
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

from aexapp.custom_indicators import CustomIndicator, export_indicator, import_indicator
from aexapp.script_interpreter import PriceData, run
from aexapp.script_parser import check
from aexapp.settings import Settings

SPECIFICATION = Path(__file__).resolve().parents[2] / "docs" / "en" / "indicator-language.md"


def made_up_prices() -> PriceData:
    """Make a year of prices that go up and down."""
    closes = [100 + (i % 17) - (i % 5) + i * 0.1 for i in range(260)]
    return PriceData(closes, [c + 1 for c in closes], [c - 1 for c in closes], closes,
                     [1000 + i for i in range(260)])


def show_values(script: str) -> None:
    """Calculate a script and print the last value of each line.

    :param script: The script.
    """
    outcome = run(script, made_up_prices())
    place = "on the price chart" if outcome.on_price else "in a panel"
    for label, series in outcome.outputs:
        last = "no value" if series[-1] is None else f"{series[-1]:,.2f}"
        print(f"  {label or '(no label)':<28} {place:<20} {last}")

GOOD = 'fast = ema(close, 12)\nslow = ema(close, 26)\npanel(fast - slow, "Fast minus slow")\n'
BAD = (
    'import os\npanel(close)',
    'x = open("secret.txt")\npanel(x)',
    'panel(close.__class__)',
    'n = 20\npanel(sma(clsoe, n))',
)


def keep_export_and_import() -> None:
    """Save an indicator in a temporary settings file, export it and import it."""
    with tempfile.TemporaryDirectory() as folder:
        settings = Path(folder) / "settings.json"
        mine = CustomIndicator("Spread", "panel(high - low)\n")
        Settings(settings).set_custom_indicators([mine])
        names = [i.name for i in Settings(settings).custom_indicators]
        print("\nRead back from the settings:", names)
        exported = Path(folder) / "spread.txt"
        export_indicator(mine, exported)
        print("The exported file:")
        print(exported.read_text("utf-8"), end="")
        print("Imported next to the first one as:", import_indicator(exported, ["Spread"]).name)


def draw_in_a_chart(picture: str) -> None:
    """Draw two indicators of one's own in a chart and save a picture of it.

    :param picture: The file to write.
    """
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    from aexapp.repository import PriceRow
    from aexapp.ui.chart_window import ChartWindow
    from aexapp.ui.custom_store import CustomStore, SharedCustom
    from aexapp.ui.theme import apply_theme

    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    prices = made_up_prices()
    rows = [PriceRow("DEMO", date(2026, 1, 1) + timedelta(i), prices.open[i], prices.high[i],
                     prices.low[i], prices.close[i], prices.close[i], prices.volume[i])
            for i in range(len(prices.close))]
    mine = [CustomIndicator("Average", 'line(sma(close, 50), "50 days")'),
            CustomIndicator("Range", 'panel(sma(high - low, 10), "10 days")\nlevel(2)')]
    shared = SharedCustom(CustomStore(lambda: mine, lambda found: True))
    window = ChartWindow("DEMO", "Made-up stock", rows, custom=shared)
    window.resize(1100, 800)
    window.show()
    app.processEvents()
    window.grab().save(picture)
    print(f"\nPicture of the chart written to {picture}")
    window.close()


def main(argv: list[str]) -> int:
    """Read a good script and some bad ones, and calculate the documented examples.

    :param argv: Optional file for a picture of a chart.
    :returns: 0.
    """
    print(GOOD)
    print("  ->", check(GOOD) or "a correct script")
    for script in BAD:
        print()
        print(script)
        print("  ->", check(script))
    print("\nThe examples of the specification, last day:")
    for script in re.findall(r"```python\n(.*?)```", SPECIFICATION.read_text("utf-8"), re.S):
        show_values(script)
    print("\nDividing by zero:")
    show_values('panel(close / 0, "Impossible")')
    keep_export_and_import()
    if argv:
        draw_in_a_chart(argv[0])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
