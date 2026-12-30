"""Show the shortlist on the start page, then walk through the indices to the AEX and back.

Run from the project root::

    python scripts/examples/start_page_demo.py [folder]

It works offline on made-up prices in a temporary database and settings file, and shows no
window. With a folder name it also saves three pictures there: the start page without and
with a shortlist, the list of indices and the AEX overview.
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
    """Make 30 days of gently rising prices for every instrument.

    :param instruments: What to make prices for.
    :returns: The rows.
    """
    first = date.today() - timedelta(days=30)
    return [
        PriceRow(item.symbol, first + timedelta(days=day), 100 + n + day, 102 + n + day,
                 99 + n + day, 101 + n + day, 101 + n + day, 1000)
        for n, item in enumerate(instruments) for day in range(30)
    ]


def main(argv: list[str]) -> int:
    """Show each page and say what is on it.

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
        window = aexapp_app._build_window(repo, settings)
        window.resize(1300, 640)
        window.reload()
        window.show()

        def picture(name: str) -> None:
            app.processEvents()
            if folder is not None:
                window.grab().save(str(folder / f"{name}.png"))

        def report(what: str) -> None:
            app.processEvents()
            table = f"{window.proxy.rowCount()} rows" if window.table.isVisible() else "no table"
            print(f"{what:28}: {table}")

        def shortlist(what: str) -> None:
            app.processEvents()
            if window.pages.currentWidget() is window.empty_shortlist:
                print(f"{what:28}: asks to choose stocks")
                return
            heads = [window.model.headerData(c, Qt.Horizontal)
                     for c in range(window.model.columnCount())
                     if not window.table.isColumnHidden(c)]
            print(f"{what:28}: {window.proxy.rowCount()} rows ({', '.join(heads)})")

        shortlist("Start page, none chosen")
        picture("shortlist-empty")
        settings.set_watchlist(["ASML.AS", "AD.AS"])  # what "Choose stocks..." saves
        window.reload()
        shortlist("Start page, two chosen")
        picture("start-page")
        window.start_page.indices_button.click()
        report("Indices")
        print("  listed:", ", ".join(b.text() for b in window.index_screen.buttons))
        picture("indices")
        window.index_screen.buttons[0].click()
        report("After AEX")
        picture("aex")
        window.back_button.click()
        report("Back")
        window.back_button.click()
        shortlist("Back again")
        window.close()
        window.deleteLater()
        app.processEvents()
        repo.close()
    if folder is not None:
        print(f"Saved four pictures in {folder}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
