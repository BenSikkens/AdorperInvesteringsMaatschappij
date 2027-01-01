"""Show the screens in the house colours, and how readable each pair of colours is.

Run from the project root::

    python scripts/examples/theme_demo.py [folder]

It works offline, with made-up prices in a temporary database and settings file. With a
folder name it also saves pictures of the screens there.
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
from aexapp import colours  # noqa: E402
from aexapp.instruments import load_instruments  # noqa: E402
from aexapp.repository import PriceRepository, PriceRow  # noqa: E402
from aexapp.settings import Settings  # noqa: E402
from aexapp.ui.indicator_guide import IndicatorGuide  # noqa: E402
from aexapp.ui.indicator_screen import IndicatorScreen, SharedIndicators  # noqa: E402
from aexapp.ui.theme import apply_theme  # noqa: E402
from aexapp.ui.welcome_dialog import WelcomeDialog  # noqa: E402


def main(argv: list[str]) -> int:
    """Print the contrast of every pair and open the screens.

    :param argv: Optional folder for the pictures.
    :returns: 0, or 1 when a pair is below 4.5 to 1.
    """
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    folder = Path(argv[0]) if argv else None
    ratios = [colours.contrast(*pair) for pair in colours.TEXT_PAIRS]
    print(f"Pairs of text and background : {len(ratios)}")
    print(f"Weakest contrast             : {min(ratios):.1f} to 1 (at least 4.5 is needed)")
    print(f"Gold on chalk white          : "
          f"{colours.contrast(colours.OLD_GOLD, colours.CHALK_WHITE):.1f} to 1, so lines only")
    with tempfile.TemporaryDirectory() as tmp:
        repo = PriceRepository.at_path(Path(tmp) / "demo.db")
        instruments = load_instruments()
        repo.upsert_instruments(instruments)
        start = date.today() - timedelta(days=30)
        repo.upsert_prices([
            PriceRow(i.symbol, start + timedelta(days=d), 100, 101, 99,
                     100 + (d % 7) * (1 if n % 3 else -1), 100, 10)
            for n, i in enumerate(instruments) for d in range(30)])
        settings = Settings(Path(tmp) / "settings.json")
        settings.set_watchlist(["AD.AS", "ASML.AS", "HEIA.AS", "INGA.AS", "SAP.DE", "SHELL.AS"])
        window = aexapp_app._build_window(repo, settings)
        window.resize(1300, 640)
        window.show()
        window.reload()
        shots = []

        def picture(widget, name: str) -> None:
            app.processEvents()
            shots.append(name)
            if folder is not None:
                widget.grab().save(str(folder / f"theme-{name}.png"))

        window.table.selectRow(1)
        picture(window, "start-page")
        window.show_indices()
        picture(window, "indices")
        overview = window.show_index(0)
        overview.table.selectRow(2)
        picture(overview, "overview")
        welcome = WelcomeDialog(window)
        welcome.adjustSize()
        picture(welcome, "welcome")
        store = window._indicator_store
        screen = IndicatorScreen(SharedIndicators(store), "en")
        screen.adjustSize()
        picture(screen, "indicators")
        guide = IndicatorGuide()
        guide.resize(560, 420)
        picture(guide, "guide")
        print(f"Screens drawn                : {', '.join(shots)}")
        for widget in (welcome, screen, guide, window):
            widget.close()
        window.deleteLater()
        app.processEvents()
        repo.close()
    if folder is not None:
        print(f"Saved {len(shots)} pictures in {folder}")
    return 0 if min(ratios) >= 4.5 else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
