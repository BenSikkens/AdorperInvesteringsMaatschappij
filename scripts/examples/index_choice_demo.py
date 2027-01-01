"""Show what changes when an index is not used.

Run from the project root::

    python scripts/examples/index_choice_demo.py [folder]

It works offline: prices are made up and the database and settings file are temporary. With
a folder name it also saves two pictures there: the list of indices with the DAX unused,
and with no index in use.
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
from aexapp.download import not_offered, unused_indexes  # noqa: E402
from aexapp.instruments import load_instruments  # noqa: E402
from aexapp.repository import PriceRepository, PriceRow  # noqa: E402
from aexapp.settings import Settings  # noqa: E402
from aexapp.watchlist import index_members, list_choices  # noqa: E402


def main(argv: list[str]) -> int:
    """Untick the indices one by one and say what that changes.

    :param argv: Optional folder for the pictures.
    :returns: 0.
    """
    app = QApplication.instance() or QApplication([])
    folder = Path(argv[0]) if argv else None
    instruments = load_instruments()
    members = dict((symbols[0], symbols) for _, symbols in index_members(instruments))
    with tempfile.TemporaryDirectory() as tmp:
        repo = PriceRepository.at_path(Path(tmp) / "demo.db")
        repo.upsert_instruments(instruments)
        yesterday = date.today() - timedelta(days=1)
        repo.upsert_prices(
            [PriceRow(i.symbol, yesterday, 100, 101, 99, 100, 100, 10) for i in instruments])
        settings = Settings(Path(tmp) / "settings.json")
        settings.set_watchlist(["ASML.AS", "SAP.DE"])
        window = aexapp_app._build_window(repo, settings)
        window.resize(1300, 640)
        window.show()
        window.reload()
        window.show_indices()
        screen = window.index_screen

        def report(what: str) -> None:
            listed = list_choices(repo)
            unused = unused_indexes({i.symbol for i in instruments if i.optional},
                                    settings.unused_indexes, settings.added_indexes)
            hidden = not_offered(members, unused, settings.watchlist)
            openable = [b.text() for b in screen.buttons if b.isEnabled()]
            print(f"{what}:")
            print(f"  can be opened      : {', '.join(openable) or 'none'}")
            print(f"  downloaded at start: {len(window.startup_symbols())} instruments")
            print(f"  offered for the shortlist: {len(listed) - len(hidden)} of {len(listed)}")

        def picture(name: str) -> None:
            app.processEvents()
            if folder is not None:
                window.grab().save(str(folder / f"{name}.png"))

        report("AEX and DAX used (the default)")
        screen.use_boxes[3].setChecked(False)
        report("DAX unticked (SAP stays on the shortlist)")
        picture("indices-dax-unused")
        screen.use_boxes[0].setChecked(False)
        report("Nothing in use")
        print(f"  the screen says    : {screen.none_used.text()}")
        picture("indices-none-used")
        print(f"Saved in the settings: {', '.join(sorted(settings.unused_indexes))}")
        screen.use_boxes[3].setChecked(True)
        dax = window.show_index(3)
        print(f"DAX ticked again: {dax.table.entries_model.rowCount()} rows, prices still there")
        window.close()
        window.deleteLater()
        app.processEvents()
        repo.close()
    if folder is not None:
        print(f"Saved two pictures in {folder}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
