"""Show the shortlist as a panel at the right of the start page, unfolded and folded.

Run from the project root::

    python scripts/examples/shortlist_panel_demo.py [folder]

It works offline, with made-up prices in a temporary database and settings file. With a
folder name it also saves two pictures there.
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
    """Fold and unfold the panel and say what changes.

    :param argv: Optional folder for the pictures.
    :returns: 0.
    """
    app = QApplication.instance() or QApplication([])
    folder = Path(argv[0]) if argv else None
    with tempfile.TemporaryDirectory() as tmp:
        repo = PriceRepository.at_path(Path(tmp) / "demo.db")
        instruments = load_instruments()
        repo.upsert_instruments(instruments)
        start = date.today() - timedelta(days=30)
        repo.upsert_prices([
            PriceRow(i.symbol, start + timedelta(days=d), 100, 101, 99, 100 + d % 7, 100, 10)
            for i in instruments for d in range(30)])
        settings = Settings(Path(tmp) / "settings.json")
        settings.set_watchlist(["AD.AS", "ASML.AS", "HEIA.AS", "INGA.AS", "SAP.DE", "SHELL.AS"])
        window = aexapp_app._build_window(repo, settings)
        window.resize(1300, 640)
        window.show()
        window.reload()

        def report(what: str, picture: str) -> None:
            app.processEvents()
            side = window.side
            print(f"{what}: panel {side.width()} px, rest of the page "
                  f"{window.start_page.width()} px, table "
                  f"{'shown' if window.table.isVisible() else 'folded away'}; "
                  f"the strip is read as \"{side.handle.accessibleName()}\"")
            if folder is not None:
                window.grab().save(str(folder / f"{picture}.png"))

        report("Unfolded", "shortlist-panel")
        window.side.handle.click()
        while window.side.folding:
            app.processEvents()
        report("Folded  ", "shortlist-folded")
        print(f"Remembered for the next start: folded = {Settings(settings.path).shortlist_folded}")
        window.close()
        window.deleteLater()
        app.processEvents()
        repo.close()
    if folder is not None:
        print(f"Saved two pictures in {folder}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
