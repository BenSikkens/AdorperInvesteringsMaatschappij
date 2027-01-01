"""Show what is downloaded at startup, for a few choices of the tick boxes.

Run from the project root::

    python scripts/examples/startup_download_demo.py [folder]

It works offline: prices are made up, the database and settings file are temporary and the
"download" only notes which instruments were asked for. With a folder name it also saves two
pictures there: the list of indices with its tick boxes, and an index without prices.
"""

from __future__ import annotations

import os
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp import app as aexapp_app  # noqa: E402
from aexapp.instruments import load_instruments  # noqa: E402
from aexapp.repository import PriceRepository, PriceRow  # noqa: E402
from aexapp.settings import Settings  # noqa: E402


def main(argv: list[str]) -> int:
    """Tick and untick, and say what a start and "Update now" would download.

    :param argv: Optional folder for the pictures.
    :returns: 0.
    """
    app = QApplication.instance() or QApplication([])
    folder = Path(argv[0]) if argv else None
    asked: list[list[str]] = []
    # Instead of contacting Yahoo, only note which instruments the app asks for.
    aexapp_app.refresh = lambda source, repo, instruments, **options: asked.append(
        [i.symbol for i in instruments])
    instruments = load_instruments()
    with tempfile.TemporaryDirectory() as tmp:
        repo = PriceRepository.at_path(Path(tmp) / "demo.db")
        repo.upsert_instruments(instruments)
        # Prices for the AEX only, so the DAX has something to offer.
        yesterday = date.today() - timedelta(days=1)
        repo.upsert_prices([
            PriceRow(i.symbol, yesterday, 100, 101, 99, 100, 100, 10) for i in instruments
            if i.symbol == "^AEX" or "^AEX" in i.member_of])
        settings = Settings(Path(tmp) / "settings.json")
        settings.set_watchlist(["ASML.AS", "SAP.DE"])
        window = aexapp_app._build_window(repo, settings)
        window.resize(1300, 640)
        window.show()
        window.reload()
        screen = window.index_screen

        def report(what: str) -> None:
            symbols = window.startup_symbols()
            german = sum(s.endswith(".DE") or s == "^GDAXI" for s in symbols)
            print(f"{what:34}: {len(symbols):2} instruments at startup, {german} German")

        def picture(name: str, shown=None) -> None:
            app.processEvents()
            if folder is not None:
                (shown or window).grab().save(str(folder / f"{name}.png"))

        report("Everything ticked (the default)")
        screen.boxes[3].setChecked(False)
        report("DAX unticked")
        screen.shortlist_box.setChecked(False)
        report("DAX and shortlist unticked")
        screen.boxes[0].setChecked(False)
        report("Nothing ticked")
        print(f"{'Saved in the settings':34}: {', '.join(sorted(settings.startup_skip))}")

        window.show_indices()
        picture("indices-ticks")
        dax = window.show_index(3)
        app.processEvents()
        print(f"{'Opening the DAX':34}: {dax.missing_label.text()}")
        picture("dax-missing", dax)
        dax.download_button.click()
        window._dialog.wait()
        while window.update_running:
            app.processEvents()
        print(f"{'Its Download button asked for':34}: {len(asked[-1])} instruments")
        window.close()
        window.deleteLater()
        app.processEvents()
        repo.close()
    if folder is not None:
        print(f"Saved two pictures in {folder}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
