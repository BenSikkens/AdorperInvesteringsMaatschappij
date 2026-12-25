"""Demonstrate that chart indicator choices are saved and restored (task 43).

Run from the project root::

    .venv/bin/python scripts/examples/indicator_settings_demo.py

Works without a display (Qt's offscreen platform) and without a network, on
made-up prices, and uses a temporary settings file, never yours. It opens a chart,
turns on the SMA, Bollinger Bands, RSI and MACD with their own parameters, prints
the saved JSON, opens a second chart (as after a restart) to show the choice
restored, damages the file by hand to show the defaults come back and a clean file
is kept aside, and finally points the settings at a place that cannot be written to,
to show the plain message and that the chart keeps working.
"""

import json
import logging
import math
import os
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import BollingerSetting, IndicatorSettings, MacdSetting  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.settings import Settings  # noqa: E402
from aexapp.ui.chart_window import ChartWindow, IndicatorStore  # noqa: E402


def made_up_rows() -> list[PriceRow]:
    """Build 300 days of invented prices.

    :returns: Price rows for the symbol ``DEMO``.
    """
    rows = []
    for i in range(300):
        close = 100 + i * 0.1 + 6 * math.sin(i / 10)
        rows.append(PriceRow("DEMO", date(2025, 6, 1) + timedelta(days=i),
                             close - 0.5, close + 1, close - 1, close, close, 1000))
    return rows


def store_for(settings: Settings) -> IndicatorStore:
    """Connect a chart to ``settings`` the way the app does.

    :param settings: The settings file to use.
    :returns: The store to give to :class:`ChartWindow`.
    """
    return IndicatorStore(
        load=lambda: IndicatorSettings.from_dict(settings.indicators),
        save=lambda chosen: settings.set_indicators(chosen.to_dict()),
    )


def summary(window: ChartWindow) -> str:
    """Describe which indicators a chart shows.

    :param window: The chart window.
    :returns: For example ``"SMA 20, RSI 14"``, or ``"none"``.
    """
    flags = (
        (window.overlays.sma, window.sma_check),
        (window.overlays.ema, window.ema_check),
        (window.bollinger.on, window.band_check),
        (window.rsi.on, window.rsi_check),
        (window.macd.on, window.macd_check),
    )
    names = [box.text() for on, box in flags if on]
    return ", ".join(names) or "none"


def main() -> int:
    """Run the demonstration and print what happens.

    :returns: Process exit code.
    """
    logging.disable(logging.CRITICAL)  # the app logs these problems; keep the demo output short
    _app = QApplication(sys.argv[:1])
    rows = made_up_rows()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "settings.json"
        first = ChartWindow("DEMO", "Demo", rows, store_for(Settings(path)))
        print(f"First chart opens with: {summary(first)}")
        first.sma_check.setChecked(True)
        first.set_bollinger(BollingerSetting(True, 30, 2.5))
        first.rsi_period.setValue(9)
        first.rsi_check.setChecked(True)
        first.set_macd(MacdSetting(True, 8, 21, 5))
        print(f"After the user's choices: {summary(first)}")
        print("Saved in settings.json:")
        print(json.dumps(json.loads(path.read_text(encoding="utf-8"))["indicators"], indent=1))
        first.close()

        second = ChartWindow("DEMO", "Demo", rows, store_for(Settings(path)))
        print(f"\nA new chart (as after a restart) opens with: {summary(second)}")
        print(f"  RSI panel visible: {second.rsi_plot.isVisible()}, "
              f"MACD panel visible: {second.macd_plot.isVisible()}")
        second.close()

        path.write_text('{"indicators": {"panels": {"rsi": {"on": true, "period": "x"}}}}',
                        encoding="utf-8")
        third = ChartWindow("DEMO", "Demo", rows, store_for(Settings(path)))
        print(f"\nFile edited by hand with a bad RSI period: {summary(third)} "
              f"(period {third.rsi.period})")
        third.close()

        path.write_text("{ this is not json", encoding="utf-8")
        fourth = ChartWindow("DEMO", "Demo", rows, store_for(Settings(path)))
        print(f"Damaged file: chart opens with {summary(fourth)}; "
              f"damaged copy kept as {path.name}.corrupt: "
              f"{(Path(tmp) / 'settings.json.corrupt').exists()}")
        fourth.close()

        blocker = Path(tmp) / "not-a-folder"
        blocker.write_text("x", encoding="utf-8")
        stuck = ChartWindow("DEMO", "Demo", rows,
                            store_for(Settings(blocker / "settings.json")))
        stuck.show()
        stuck.rsi_check.setChecked(True)
        print(f"\nCannot write the file -> RSI still shown: {stuck.rsi_plot.isVisible()}")
        print(f"Message shown: {stuck.save_notice.isVisible()}: {stuck.save_notice.text()}")
        stuck.close()
    QApplication.processEvents()
    QApplication.sendPostedEvents(None, 0)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
