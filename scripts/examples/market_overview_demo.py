"""Look at the market overview on the start page (task 93).

Run from the project root::

    .venv/bin/python scripts/examples/market_overview_demo.py [PICTURE_FOLDER]

It works offline on made-up prices in a temporary folder and shows no window. It prints the
"Markets" rows, opens one index from there and closes it, and opens "Settings". With a
folder name it saves ``start-page.png`` and ``settings.png``.
"""

from __future__ import annotations

import os
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.app import _build_window  # noqa: E402
from aexapp.instruments import core_instruments, load_instruments  # noqa: E402
from aexapp.repository import PriceRepository, PriceRow  # noqa: E402
from aexapp.settings import Settings  # noqa: E402
from aexapp.ui.theme import apply_theme  # noqa: E402
from aexapp.ui.watchlist_model import COLUMNS  # noqa: E402


def fill(repo: PriceRepository) -> None:
    """Store 90 days of made-up prices for the AEX and DAX and their stocks.

    :param repo: Where to store them.
    """
    instruments = core_instruments(load_instruments())
    repo.upsert_instruments(instruments)
    for number, item in enumerate(instruments):
        base = 900.0 if item.type == "index" else 40.0 + number
        repo.upsert_prices(
            PriceRow(item.symbol, date(2026, 10, 1) + timedelta(days=i), base, base * 1.2,
                     base * 0.9, base * (1 + ((i * (number + 3)) % 17 - 8) / 100),
                     base, 1000)
            for i in range(90))


def markets(window) -> None:
    """Print the rows of the markets panel.

    :param window: The main window.
    """
    model = window.start_page.markets.model
    for row in range(model.rowCount()):
        name, close, change = (model.index(row, COLUMNS.index(c)).data()
                               for c in ("Name", "Last close", "Change"))
        print(f"  {name:6} {close:>10}  {change}")


def main() -> None:
    """Show the start page, open an index from it and open the settings."""
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    shots = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    with tempfile.TemporaryDirectory() as folder:
        repo = PriceRepository.at_path(Path(folder) / "prices.db")
        settings = Settings(Path(folder) / "settings.json")
        settings.set_watchlist(["ASML.AS", "SHELL.AS", "SAP.DE"])
        fill(repo)
        window = _build_window(repo, settings)
        window.reload()
        window.show()
        app.processEvents()
        print("Markets on the start page:")
        markets(window)
        if shots:
            shots.mkdir(parents=True, exist_ok=True)
            window.grab().save(str(shots / "start-page.png"))
        window.start_page.markets.opened.emit(1)
        app.processEvents()
        opened = next(iter(window.index_windows.values()))
        print(f"Opened: a window '{opened.windowTitle()}' with "
              f"{opened.table.proxy.rowCount()} rows")
        opened.close()
        app.processEvents()
        row = window.start_page.markets.table.currentIndex().row()
        print(f"Back on the start page, row {row + 1} chosen")
        window.start_page.settings_button.click()
        app.processEvents()
        dialog = window.settings_dialog
        print("Under Settings: " + ", ".join(
            w.text() for w in (dialog.link_box, dialog.rendering_box, dialog.indicator_button)))
        if shots:
            dialog.grab().save(str(shots / "settings.png"))
        dialog.close()
        window.close()
        repo.close()


if __name__ == "__main__":
    main()
