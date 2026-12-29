"""Tick indicators on the settings screen and watch the charts follow.

Run from the project root::

    python scripts/examples/indicator_screen_demo.py [folder]

It works offline on made-up prices with a temporary settings file and shows no window.
With a folder name it also saves pictures of the screen and of a chart that followed it.
"""

from __future__ import annotations

import os
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import PANEL_SWITCHES, PRICE_SWITCHES, IndicatorSettings, is_on  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.settings import Settings  # noqa: E402
from aexapp.ui.chart_window import ChartWindow, IndicatorStore  # noqa: E402
from aexapp.ui.indicator_screen import IndicatorScreen, SharedIndicators  # noqa: E402


def rows() -> list[PriceRow]:
    """Make 200 days of wavy made-up prices.

    :returns: The rows.
    """
    out = []
    for i in range(200):
        price = 100 + (i % 40 if i % 80 < 40 else 40 - i % 40) + i * 0.1
        out.append(PriceRow("DEMO", date(2026, 1, 1) + timedelta(days=i), price, price + 2,
                            price - 2, price + 1, price + 1, 1000 + i % 30 * 100))
    return out


def main(argv: list[str]) -> int:
    """Tick some indicators and report what the charts show.

    :param argv: Optional folder for the pictures.
    :returns: 0.
    """
    app = QApplication.instance() or QApplication([])
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "settings.json"
        store = IndicatorStore(
            load=lambda: IndicatorSettings.from_dict(Settings(path).indicators),
            save=lambda chosen: Settings(path).set_indicators(chosen.to_dict()))
        shared = SharedIndicators(store)

        def on(chart: ChartWindow) -> str:
            found = [k for k in (*PRICE_SWITCHES, *PANEL_SWITCHES)
                     if is_on(chart.indicator_settings, k)]
            return ", ".join(found) or "none"

        chart = ChartWindow("DEMO", "Demo", rows(), shared)
        screen = IndicatorScreen(shared)
        print(f"Open chart before           : {on(chart)}")
        for key in ("sma", "bollinger", "rsi", "macd"):
            screen.boxes[key].setChecked(True)
        print(f"Open chart after four ticks : {on(chart)}")
        later = ChartWindow("DEMO", "Demo", rows(), shared)
        print(f"Chart opened afterwards     : {on(later)}")
        later.macd_check.setChecked(False)
        print(f"MACD unticked in that chart : screen ticked = {screen.boxes['macd'].isChecked()}")
        again = SharedIndicators(store).load()
        print("After a restart             :",
              ", ".join(k for k in (*PRICE_SWITCHES, *PANEL_SWITCHES) if is_on(again, k)))
        if argv:
            folder = Path(argv[0])
            screen.show()
            chart.resize(1000, 800)
            chart.show()
            app.processEvents()
            screen.grab().save(str(folder / "indicator-screen.png"))
            chart.grab().save(str(folder / "indicator-chart.png"))
            print(f"Saved two pictures in {folder}")
        for widget in (screen, chart, later):
            widget.close()
            widget.deleteLater()
            app.processEvents()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
