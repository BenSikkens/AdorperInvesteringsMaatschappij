"""Open two indices side by side, each in a window of its own (task 90).

Run from the project root::

    .venv/bin/python scripts/examples/index_windows_demo.py [PICTURE_FOLDER]

It works offline on made-up prices in a temporary database and settings file, and shows no
window. It opens the AEX and the DAX, asks for the AEX again, opens a chart from the DAX
window, closes the DAX with Esc and closes the app. With a folder name it saves
``aex-window.png`` and ``dax-window.png``.
"""

from __future__ import annotations

import os
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.app import _build_window  # noqa: E402
from aexapp.instruments import core_instruments, load_instruments  # noqa: E402
from aexapp.repository import PriceRepository, PriceRow  # noqa: E402
from aexapp.settings import Settings  # noqa: E402
from aexapp.ui.theme import apply_theme  # noqa: E402


def fill(repo: PriceRepository) -> None:
    """Store 60 days of made-up prices for the AEX and DAX stocks."""
    instruments = core_instruments(load_instruments())
    repo.upsert_instruments(instruments)
    start = date.today() - timedelta(days=60)
    repo.upsert_prices([
        PriceRow(i.symbol, start + timedelta(days=d), 100, 103, 98,
                 100 + (d + n) % 9, 100 + (d + n) % 9, 1000)
        for n, i in enumerate(instruments) for d in range(60)])


def open_windows(window) -> str:
    """Name the index windows that are open."""
    return ", ".join(w.windowTitle() for w in window.index_windows.values()) or "none"


def main(argv: list[str]) -> int:
    """Walk through two index windows.

    :param argv: Optional folder for two pictures.
    :returns: 0.
    """
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    folder = Path(argv[0]) if argv else None
    with tempfile.TemporaryDirectory() as tmp:
        repo = PriceRepository.at_path(Path(tmp) / "demo.db")
        try:
            fill(repo)
            window = _build_window(repo, Settings(Path(tmp) / "settings.json"))
            window.reload()
            window.show()
            window.show_indices()
            buttons = window.index_screen.buttons

            buttons[0].click()
            buttons[3].click()
            app.processEvents()
            print(f"Opened AEX and DAX          : {open_windows(window)}")
            print(f"The list of indices stays   : "
                  f"{window.pages.currentWidget() is window.index_screen}")
            aex = window.index_windows[0]
            dax = window.index_windows[3]
            print(f"Rows per window             : AEX {aex.table.proxy.rowCount()}, "
                  f"DAX {dax.table.proxy.rowCount()}")
            buttons[0].click()
            app.processEvents()
            print(f"Asked for the AEX again     : {len(window.index_windows)} windows, "
                  f"the same one: {window.index_windows[0] is aex}")
            if folder is not None:
                folder.mkdir(parents=True, exist_ok=True)
                aex.grab().save(str(folder / "aex-window.png"))
                dax.grab().save(str(folder / "dax-window.png"))

            dax.table.opened.emit(dax.table.shown_entries()[1])
            chart = window.charts[-1]
            app.processEvents()
            print(f"Chart from the DAX window   : {chart.windowTitle()}")
            chart.close()

            app.processEvents()
            QTest.keyClick(dax.table, Qt.Key_Escape)  # the keyboard is back in the DAX window
            app.processEvents()
            print(f"Esc in the DAX window       : still open {open_windows(window)}")
            print(f"Focus back on               : {window.focusWidget().text()}")
            window.close()
            app.processEvents()
            print(f"Closed the app, still open  : {open_windows(window)}")
        finally:
            repo.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
