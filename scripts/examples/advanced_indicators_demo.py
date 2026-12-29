"""Demonstrate the folded "Advanced" indicator controls (task 62).

Run from the project root::

    .venv/bin/python scripts/examples/advanced_indicators_demo.py [PICTURE_FOLDER]

Works offline with made-up prices and a temporary settings file; it never touches
your own data. It opens a chart the way a new user sees it, then:

1. lists which controls are in view (the moving averages and the "Advanced" button),
2. opens "Advanced" and turns on the RSI and the MACD,
3. folds it again: the indicators stay drawn and the button names them,
4. opens a second chart from the same settings file, as a restart would: it comes
   up folded, because that is how the first one was left, then expanded after the
   section was left open.

Needs a display, or ``QT_QPA_PLATFORM=offscreen``. With a folder name it saves
``folded.png`` and ``open.png``.
"""

import os
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import IndicatorSettings  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.settings import Settings  # noqa: E402
from aexapp.ui.chart_window import ChartWindow, IndicatorStore  # noqa: E402


def made_up_rows(n: int = 260) -> list[PriceRow]:
    """Return ``n`` days of a drifting, wobbling made-up price."""
    start = date(2026, 1, 1)
    rows = []
    for i in range(n):
        close = 100 + i * 0.15 + 6 * ((i % 23) / 23 - 0.5)
        rows.append(PriceRow("DEMO.AS", start + timedelta(days=i), close - 0.5, close + 1.2,
                             close - 1.4, close, close, 10_000 + 50 * (i % 17)))
    return rows


def visible(window: ChartWindow) -> str:
    """Name the indicator controls that are in view."""
    controls = {
        "SMA": window.sma_check, "EMA": window.ema_check,
        "Bollinger Bands": window.band_check, "RSI": window.rsi_check,
        "MACD": window.macd_check,
    }
    shown = [name for name, widget in controls.items() if widget.isVisible()]
    return ", ".join(shown) or "none"


def open_chart(settings_path: Path) -> ChartWindow:
    """Open a chart whose indicator choice is kept in ``settings_path``."""
    settings = Settings(settings_path)
    store = IndicatorStore(
        load=lambda: IndicatorSettings.from_dict(settings.indicators),
        save=lambda chosen: settings.set_indicators(chosen.to_dict()),
    )
    window = ChartWindow("DEMO.AS", "Demo", made_up_rows(), store)
    window.resize(1000, 700)
    window.show()
    QApplication.processEvents()
    return window


def main(folder: Path | None) -> int:
    """Play the steps above.

    :param folder: Where to save the two pictures, or ``None``.
    :returns: Process exit code.
    """
    _app = QApplication.instance() or QApplication(sys.argv[:1])
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "settings.json"
        window = open_chart(path)
        print(f"1. New chart, button '{window.advanced_button.text()}'")
        print(f"   controls in view: {visible(window)}")

        window.advanced_button.click()
        window.rsi_check.setChecked(True)
        window.macd_check.setChecked(True)
        QApplication.processEvents()
        print(f"2. Advanced opened, RSI and MACD on: button '{window.advanced_button.text()}'")
        print(f"   controls in view: {visible(window)}")
        if folder is not None:
            window.grab().save(str(folder / "open.png"))

        window.advanced_button.click()
        QApplication.processEvents()
        print(f"3. Folded again: button '{window.advanced_button.text()}'")
        print(f"   controls in view: {visible(window)}; "
              f"RSI panel drawn: {window.rsi_plot.isVisible()}, "
              f"MACD panel drawn: {window.macd_plot.isVisible()}")
        if folder is not None:
            window.grab().save(str(folder / "folded.png"))
        window.close()
        window.deleteLater()      # gone before Python shuts down
        QApplication.processEvents()

        second = open_chart(path)
        print(f"4. Next chart (same settings file): button '{second.advanced_button.text()}'")
        second.advanced_button.click()
        second.close()
        second.deleteLater()      # gone before Python shuts down
        QApplication.processEvents()
        third = open_chart(path)
        print(f"   after leaving it open: button '{third.advanced_button.text()}', "
              f"controls in view: {visible(third)}")
        third.close()
        third.deleteLater()      # gone before Python shuts down
        QApplication.processEvents()
    return 0


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    raise SystemExit(main(out))
