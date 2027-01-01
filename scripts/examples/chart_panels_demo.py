"""Demonstrate charts with attached panels: the combined interface (task 72, variant 3).

Run from the project root::

    .venv/bin/python scripts/examples/chart_panels_demo.py [PICTURE_FOLDER]

Works offline with made-up prices, a temporary database and a temporary settings file; it
never touches your own data. It builds the window the app opens, then:

1. opens the chart of one stock: a window of its own with the indicator controls and the
   details of the stock attached as panels,
2. switches on the RSI from the indicators panel,
3. opens a second chart: another window, with its own details, moved a little aside,
4. hides the indicators panel of one, moves its details panel to the bottom and closes it,
5. opens a chart again: the arrangement is back (also from a new window on the same settings
   file),
6. resets the layout.

Needs a display, or ``QT_QPA_PLATFORM=offscreen``. With a folder name it saves ``chart.png``
(the first chart) and ``rearranged.png``.
"""

import os
import random
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.instruments import load_instruments  # noqa: E402
from aexapp.repository import PriceRepository, PriceRow  # noqa: E402
from aexapp.settings import Settings  # noqa: E402
from aexapp.ui.chart_panels import ChartPanelsMainWindow, ChartPanelsWindow, LayoutChoice  # noqa: E402
from aexapp.watchlist import build_watchlist  # noqa: E402


def fill(repo: PriceRepository) -> None:
    """Store about two years of made-up prices for every instrument.

    :param repo: An empty repository.
    """
    repo.upsert_instruments(load_instruments())
    end = date.today()
    while end.weekday() > 4:
        end -= timedelta(days=1)
    for instrument in load_instruments():
        rng = random.Random(instrument.symbol)
        price, day, rows = rng.uniform(20, 300), end - timedelta(days=600), []
        while day <= end:
            if day.weekday() < 5:
                close = price * (1 + rng.gauss(0.0004, 0.014))
                rows.append(PriceRow(
                    instrument.symbol, day, price, max(price, close) * 1.004,
                    min(price, close) * 0.996, close, close, rng.randint(50_000, 2_000_000)))
                price = close
            day += timedelta(days=1)
        repo.upsert_prices(rows)


def open_window(repo: PriceRepository, settings: Settings) -> ChartPanelsMainWindow:
    """Build and show the main window on stored data.

    :param repo: Where the prices are.
    :param settings: Where the arrangement is kept.
    :returns: The shown window.
    """
    window = ChartPanelsMainWindow(
        load_entries=lambda: build_watchlist(repo),
        load_prices=lambda symbol: repo.get_prices([symbol]),
        layout_choice=LayoutChoice(load=lambda: settings.chart_layout,
                                   save=settings.set_chart_layout),
    )
    window.reload()
    window.show()
    QApplication.processEvents()
    return window


def open_chart(window: ChartPanelsMainWindow, symbol: str) -> ChartPanelsWindow:
    """Open the chart of a stock the way a double-click does.

    :param window: The main window.
    :param symbol: Ticker.
    :returns: The new chart window.
    """
    row = next(r for r in range(window.proxy.rowCount())
               if window.proxy.index(r, 1).data() == symbol)
    window.table.opened.emit(window.table.shown_entries()[row])
    QApplication.processEvents()
    return window.charts[-1]


def panels(chart: ChartPanelsWindow) -> str:
    """Describe the panels of a chart window: where each sits and whether it is in view.

    :param chart: The chart window.
    :returns: One line.
    """
    areas = {Qt.LeftDockWidgetArea: "left", Qt.RightDockWidgetArea: "right",
             Qt.BottomDockWidgetArea: "bottom", Qt.TopDockWidgetArea: "top"}
    return ", ".join(
        f"{d.windowTitle()} ({areas.get(chart.dockWidgetArea(d), '?')}, "
        f"{'in view' if d.isVisible() else 'hidden'})" for d in chart.docks)


def main(folder: Path | None) -> int:
    """Play the steps above.

    :param folder: Where to save the pictures, or ``None``.
    :returns: Process exit code.
    """
    app = QApplication.instance() or QApplication(sys.argv[:1])
    with tempfile.TemporaryDirectory() as tmp:
        repo = PriceRepository.at_path(Path(tmp) / "demo.db")
        settings_path = Path(tmp) / "settings.json"
        fill(repo)
        window = open_window(repo, Settings(settings_path))

        first = open_chart(window, "ASML.AS")
        print(f"1. Chart of ASML: a window of its own: {first.isWindow()}, "
              f"title '{first.windowTitle()}'")
        print(f"   Panels: {panels(first)}")
        for line in first.details_label.text().replace("</p>", "\n").split("\n")[:3]:
            print("   " + line.replace("<p><b>", "").replace("</b><br>", ": ")
                  .replace("<b>", "").replace("</b>", ""))
        first.chart.rsi_check.click()
        app.processEvents()
        print(f"2. RSI ticked in the indicators panel: RSI panel drawn: "
              f"{first.chart.rsi_plot.isVisible()}")
        if folder is not None:
            first.grab().save(str(folder / "chart.png"))

        second = open_chart(window, "ADYEN.AS")
        print(f"3. Chart of Adyen: another window ({len(window.charts)} open), placed beside "
              f"the first, not on top of it: {second.pos() != first.pos()}")
        print(f"   Its details are its own: {'Adyen' in second.details_label.text()}")
        second.close()
        app.processEvents()

        first.indicator_dock.hide()
        first.addDockWidget(Qt.BottomDockWidgetArea, first.details_dock)
        first.resizeDocks([first.details_dock], [220], Qt.Vertical)
        app.processEvents()
        print(f"4. Rearranged: {panels(first)}")
        if folder is not None:
            first.grab().save(str(folder / "rearranged.png"))
        first.close()
        app.processEvents()
        print(f"   Saved in the settings file: {len(Settings(settings_path).chart_layout)} "
              "characters")

        again = open_window(repo, Settings(settings_path))
        third = open_chart(again, "ASML.AS")
        print(f"5. New window, same settings file, chart of ASML: {panels(third)}")
        third.reset_layout()
        app.processEvents()
        print(f"6. Reset layout: {panels(third)}")
        third.close()
        app.processEvents()
        again.close()
        window.close()
        repo.close()
    return 0


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    raise SystemExit(main(out))
