"""Open the list of indices without reading price history (task 92).

Run from the project root::

    .venv/bin/python scripts/examples/fast_index_list_demo.py

It works offline on made-up prices in a temporary folder and shows no window. It makes a
database as an earlier version left it (without the index on the date), opens it, and
times the newest date and the list of indices.
"""

from __future__ import annotations

import os
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402

from aexapp.app import _build_window  # noqa: E402
from aexapp.instruments import core_instruments, load_instruments  # noqa: E402
from aexapp.repository import PriceRepository, PriceRow  # noqa: E402
from aexapp.repository.price_repository import prices_by_date  # noqa: E402
from aexapp.settings import Settings  # noqa: E402

#: Days of made-up prices per instrument.
DAYS = 2000


def timed(what: str, work):
    """Run ``work`` and say how long it took.

    :param what: What is timed.
    :param work: The function to run.
    :returns: What it returned.
    """
    start = time.perf_counter()
    result = work()
    print(f"{what}: {time.perf_counter() - start:.3f} s")
    return result


def old_database(path: Path) -> None:
    """Write made-up prices for the AEX and DAX and their stocks, without the new index.

    :param path: The database file.
    """
    instruments = core_instruments(load_instruments())
    repo = PriceRepository.at_path(path)
    repo.upsert_instruments(instruments)
    first = date(2021, 1, 1)
    for item in instruments:
        repo.upsert_prices(
            PriceRow(item.symbol, first + timedelta(days=i), 10, 11, 9, 10, 10, 1000)
            for i in range(DAYS))
    repo.close()
    engine = create_engine(f"sqlite:///{path}")
    prices_by_date.drop(engine)
    engine.dispose()
    print(f"An old database: {len(instruments)} instruments, {len(instruments) * DAYS:,} prices")


def main() -> None:
    """Upgrade an old database and time what opening the list of indices needs."""
    app = QApplication.instance() or QApplication([])
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "prices.db"
        old_database(path)
        repo = timed("Opening it the first time", lambda: PriceRepository.at_path(
            path, preparing=lambda: print("  (the app now says it is preparing the database)")))
        timed("Finding the newest date", repo.get_latest_date)
        window = _build_window(repo, Settings(Path(folder) / "settings.json"))
        timed("Opening the list of indices", window.show_indices)
        print(f"  {window.as_of_label.text()}")
        timed("Back to the start page", window.go_back)
        app.processEvents()
        window.close()
        repo.close()


if __name__ == "__main__":
    main()
