"""Show the logo on the start page and welcome screen, and the sizes of the app's icon.

Run from the project root::

    python scripts/examples/logo_demo.py [folder]

It works offline, with made-up prices in a temporary database. With a folder name it also
saves pictures there: the start page and the welcome screen.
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
from aexapp.ui.logo import app_icon  # noqa: E402
from aexapp.ui.welcome_dialog import WelcomeDialog  # noqa: E402


def main(argv: list[str]) -> int:
    """Open the start page and say what carries the logo.

    :param argv: Optional folder for the pictures.
    :returns: 0.
    """
    app = QApplication.instance() or QApplication([])
    app.setWindowIcon(app_icon())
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
        app.processEvents()
        welcome = WelcomeDialog(window)
        welcome.adjustSize()
        print(f"Start page logo, read aloud as: {window.start_page.logo.accessibleName()}")
        sizes = sorted(s.width() for s in app_icon().availableSizes())
        print(f"Icon sizes in pixels          : {', '.join(map(str, sizes))}")
        print(f"Shortlist rows                : {window.proxy.rowCount()}")
        if folder is not None:
            window.grab().save(str(folder / "start-page-logo.png"))
            welcome.grab().save(str(folder / "welcome-logo.png"))
            print(f"Saved two pictures in {folder}")
        welcome.close()
        window.close()
        window.deleteLater()
        app.processEvents()
        repo.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
