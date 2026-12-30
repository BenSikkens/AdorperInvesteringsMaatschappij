"""Show the charts in the house colours, and how well their lines stand out.

Run from the project root::

    python scripts/examples/chart_colours_demo.py [folder]

It works offline, with made-up prices, and saves nothing of yours. With a folder name it also
saves pictures of a price chart, the same chart with its panels, and a comparison.
"""

from __future__ import annotations

import os
import random
import sys
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp import colours  # noqa: E402
from aexapp.chartdata import (  # noqa: E402
    AtrSetting,
    BollingerSetting,
    IndicatorSettings,
    MacdSetting,
    Overlays,
    RsiSetting,
)
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402
from aexapp.ui.compare_window import CompareWindow  # noqa: E402
from aexapp.ui.theme import apply_theme  # noqa: E402


def prices(symbol: str, seed: int) -> list[PriceRow]:
    """Make a year of prices that wander.

    :param symbol: Ticker of the rows.
    :param seed: Makes the series repeatable and different from others.
    :returns: The rows.
    """
    random.seed(seed)
    rows, close, day = [], 100.0, date(2025, 9, 1)
    while len(rows) < 320:
        day += timedelta(days=1)
        if day.weekday() >= 5:
            continue
        opened = close + random.uniform(-1, 1)
        close = max(20.0, opened + random.uniform(-3, 3.1))
        volume = random.randint(800, 1500) * (4 if random.random() < 0.05 else 1)
        rows.append(PriceRow(symbol, day, opened, max(opened, close) + random.uniform(0, 1.5),
                             min(opened, close) - random.uniform(0, 1.5), close, close, volume))
    return rows


def main(argv: list[str]) -> int:
    """Print the contrast of the chart colours and open the charts.

    :param argv: Optional folder for the pictures.
    :returns: 0, or 1 when a line is below 3 to 1.
    """
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    folder = Path(argv[0]) if argv else None
    ratios = [colours.contrast(mark, colours.CHART_BACKGROUND) for mark in colours.CHART_MARKS]
    print(f"Line and mark colours         : {len(ratios)}")
    print(f"Weakest against the background: {min(ratios):.1f} to 1 (at least 3 is needed)")
    print("Spike against ordinary volume : "
          f"{colours.contrast(colours.SPIKE_COLOUR, colours.VOLUME_COLOUR):.1f} to 1")

    def picture(window, name: str, width: int, height: int) -> None:
        window.resize(width, height)
        window.show()
        app.processEvents()
        if folder is not None:
            window.grab().save(str(folder / f"chart-{name}.png"))

    chart = ChartWindow("DEMO", "Made-up share", prices("DEMO", 1))
    chart.apply_indicators(IndicatorSettings(
        overlays=Overlays(sma=True, ema=True), bollinger=BollingerSetting(on=True)))
    picture(chart, "price", 1100, 650)
    chart.apply_indicators(IndicatorSettings(
        overlays=Overlays(sma=True), rsi=RsiSetting(on=True), macd=MacdSetting(on=True),
        atr=AtrSetting(on=True)))
    picture(chart, "panels", 1100, 1000)
    print(f"Legend of the RSI panel       : {chart.rsi_legend.items[0][1].text}")
    compare = CompareWindow([(s, s, prices(s, n)) for n, s in enumerate(
        ["^AEX", "ONE", "TWO", "THREE", "FOUR", "FIVE"], start=2)])
    compare.set_relative_strength(True)
    picture(compare, "compare", 1100, 750)
    for sample, label in compare.legend.items:
        pen = sample.item.opts["pen"]
        print(f"  {label.text:6} {pen.color().name()} {pen.style().name}")
    chart.close()
    compare.close()
    if folder is not None:
        print(f"Saved 3 pictures in {folder}")
    return 0 if min(ratios) >= 3 else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
