"""Show the indices grouped by region, what ticking one downloads, and a London price.

Run from the project root::

    python scripts/examples/more_indices_demo.py [picture.png]

It works offline, with a temporary database and settings file, and downloads nothing.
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
from aexapp.instruments import core_instruments, load_instruments  # noqa: E402
from aexapp.repository import PriceRepository, PriceRow  # noqa: E402
from aexapp.settings import Settings  # noqa: E402
from aexapp.ui.theme import apply_theme  # noqa: E402


def main(argv: list[str]) -> int:
    """Walk through the list of indices and tick the AMX.

    :param argv: Optional file for a picture of the list.
    :returns: 0.
    """
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    instruments = load_instruments()
    print(f"Instruments in the list       : {len(instruments)}")
    print(f"In the pre-filled database    : {len(core_instruments(instruments))}")
    with tempfile.TemporaryDirectory() as tmp:
        repo = PriceRepository.at_path(Path(tmp) / "demo.db")
        try:
            window = aexapp_app._build_window(repo, Settings(Path(tmp) / "settings.json"))
            start = date.today() - timedelta(days=30)
            repo.upsert_prices([
                PriceRow(i.symbol, start + timedelta(days=d), 100, 101, 99, 100 + d % 7, 100, 10)
                for i in core_instruments(instruments) for d in range(30)])
            screen = window.index_screen
            window.resize(1100, 640)
            window.show()
            window.show_indices()
            app.processEvents()
            print(f"Regions                       : "
                  f"{', '.join(label.text() for label in screen.region_labels)}")
            for button, use in zip(screen.buttons, screen.use_boxes, strict=True):
                print(f"  {button.text():26} {'used' if use.isChecked() else 'not used'}")
            if argv:
                window.grab().save(argv[0])
            print(f"Downloaded at startup         : {len(window.startup_symbols())} instruments")
            screen.use_boxes[1].setChecked(True)
            print(f"After ticking the AMX         : {len(window.startup_symbols())} instruments")
            window.show_index(1)
            app.processEvents()
            print(f"Opening the AMX says          : {window.missing_label.text()}")
            repo.upsert_prices([PriceRow("BP.L", start + timedelta(days=d), 450, 455, 445, 451,
                                         451, 10) for d in range(30)])
            ftse = next(n for n, b in enumerate(screen.buttons) if b.text().startswith("FTSE 100"))
            screen.use_boxes[ftse].setChecked(True)
            window.show_index(ftse)
            app.processEvents()
            row = next(r for r in range(window.proxy.rowCount())
                       if window.proxy.index(r, 1).data() == "BP.L")
            print(f"A London price, in pence      : BP {window.proxy.index(row, 2).data()}")
            window.close()
        finally:
            repo.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
