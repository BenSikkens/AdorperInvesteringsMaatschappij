"""Show the US and world indices, a price in yen and the question before a large download.

Run from the project root::

    python scripts/examples/world_indices_demo.py [picture.png]

It works offline, with a temporary database, and downloads nothing.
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
from aexapp.download import large_download_question  # noqa: E402
from aexapp.instruments import load_instruments  # noqa: E402
from aexapp.repository import PriceRepository, PriceRow  # noqa: E402
from aexapp.settings import Settings  # noqa: E402
from aexapp.ui.theme import apply_theme  # noqa: E402
from aexapp.watchlist import benchmarks_for, build_watchlist, index_members  # noqa: E402


def main(argv: list[str]) -> int:
    """Walk through the new indices.

    :param argv: Optional file for a picture of the list of indices.
    :returns: 0.
    """
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    instruments = load_instruments()
    by_symbol = {i.symbol: i for i in instruments}
    members = index_members(instruments)
    print(f"Instruments in the list : {len(instruments)}")
    for label, symbols in members:
        if by_symbol[symbols[0]].region in ("United States", "Rest of the world"):
            print(f"  {label:<18} {len(symbols) - 1:>5} stocks")
    overall = benchmarks_for(instruments)["AAPL"].label
    in_dow = benchmarks_for(instruments, "^DJI")["AAPL"].label
    print(f"AAPL is compared with   : {overall}, and with {in_dow} when you look at that")

    with tempfile.TemporaryDirectory() as folder:
        repository = PriceRepository.at_path(Path(folder) / "demo.db")
        try:
            repository.upsert_instruments(instruments)
            repository.upsert_prices([
                PriceRow("7203.T", date(2026, 12, 1) + timedelta(n),
                         3000 + n, 3020 + n, 2990 + n, 3010 + n, 3010 + n, 1000)
                for n in range(20)])
            toyota = build_watchlist(repository, ["7203.T"])[0]
            print(f"{toyota.name:<24}: {toyota.last_close:.2f} {toyota.currency}")
            for label in ("Dow Jones", "Russell 2000"):
                count = len(dict(members)[label])
                question = large_download_question(count)
                said = question.splitlines()[0] if question else "starts without asking"
                print(f"Download {label:<15}: {said}")
            if argv:
                window = aexapp_app._build_window(
                    repository, Settings(Path(folder) / "settings.json"))
                window.resize(1100, 640)
                window.show()
                window.show_indices()
                app.processEvents()
                area = window.index_screen.region_labels[-2]
                scroll = area.parentWidget().parentWidget().parentWidget()
                scroll.verticalScrollBar().setValue(area.y())
                app.processEvents()
                window.grab().save(argv[0])
                print(f"Picture written to {argv[0]}")
                window.close()
        finally:
            repository.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
