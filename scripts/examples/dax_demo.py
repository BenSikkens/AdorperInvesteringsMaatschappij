"""Show the AEX and DAX overviews and how each stock is compared with its own index.

Run from the project root::

    python scripts/examples/dax_demo.py [folder]

It works offline on made-up prices in a temporary database and settings file, and shows no
window. With a folder name it also saves two pictures there: the DAX overview and the
comparison of a DAX stock.
"""

from __future__ import annotations

import os
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp import app as aexapp_app  # noqa: E402
from aexapp.instruments import load_instruments  # noqa: E402
from aexapp.repository import PriceRepository, PriceRow  # noqa: E402
from aexapp.settings import Settings  # noqa: E402


def prices(instruments) -> list[PriceRow]:
    """Make 60 days of prices, each instrument growing at its own pace.

    :param instruments: What to make prices for.
    :returns: The rows.
    """
    first = date.today() - timedelta(days=60)
    rows = []
    for n, item in enumerate(instruments):
        for day in range(60):
            price = 100 * (1 + 0.0005 * (n % 7 + 1)) ** day
            rows.append(PriceRow(item.symbol, first + timedelta(days=day), price, price * 1.01,
                                 price * 0.99, price, price, 1000))
    return rows


def main(argv: list[str]) -> int:
    """Walk through both indexes and a mixed shortlist.

    :param argv: Optional folder for the pictures.
    :returns: 0.
    """
    app = QApplication.instance() or QApplication([])
    folder = Path(argv[0]) if argv else None
    instruments = load_instruments()
    with tempfile.TemporaryDirectory() as tmp:
        repo = PriceRepository.at_path(Path(tmp) / "demo.db")
        repo.upsert_instruments(instruments)
        repo.upsert_prices(prices(instruments))
        settings = Settings(Path(tmp) / "settings.json")
        settings.set_watchlist(["ASML.AS", "SAP.DE"])
        window = aexapp_app._build_window(repo, settings)
        window.resize(1400, 640)
        window.reload()
        window.show()

        def headers() -> str:
            return ", ".join(window.model.headerData(c, Qt.Horizontal) for c in (8, 9, 10))

        def compare(*symbols: str):
            selection = window.table.selectionModel()
            window.table.clearSelection()
            for row in range(window.proxy.rowCount()):
                if window.proxy.index(row, 1).data() in symbols:
                    selection.select(window.proxy.index(row, 0),
                                     selection.SelectionFlag.Select | selection.SelectionFlag.Rows)
            window.compare_button.click()
            chart = window.charts[-1]
            app.processEvents()
            print(f"  compare {' + '.join(symbols):17}: {chart.windowTitle()}")
            return chart

        print("Choices:", ", ".join(b.text() for b in window.index_screen.buttons))
        for position, stock in ((0, "ASML.AS"), (1, "SAP.DE")):
            window.show_index(position)
            app.processEvents()
            print(f"{window.heading.text()}: {window.proxy.rowCount()} rows; {headers()}")
            if position == 1 and folder is not None:
                window.grab().save(str(folder / "dax.png"))
            chart = compare(stock)
            if position == 1 and folder is not None:
                chart.grab().save(str(folder / "dax-compare.png"))
            chart.close()
        window.show_index(0)
        window.go_back()
        window.go_back()
        app.processEvents()
        print(f"{window.heading.text()} on the start page: {window.proxy.rowCount()} rows")
        compare("ASML.AS", "SAP.DE").close()
        app.processEvents()
        window.close()
        window.deleteLater()
        app.processEvents()
        repo.close()
    if folder is not None:
        print(f"Saved two pictures in {folder}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
