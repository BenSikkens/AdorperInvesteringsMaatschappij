"""Demonstrate the pre-filled starting database (task 26).

Run from the project root::

    .venv/bin/python scripts/examples/seed_demo.py [SEED_FILE]

Works offline and only touches temporary folders, never your own data. Without an
argument it makes a small made-up seed; with a real one (made by
``python -m aexapp.seed build --out FILE``, which needs the network) it shows the
real numbers. It plays out what the packaged app does on start:

1. First start, no database: the seed is copied in and the history is there at once.
2. Second start (or a reinstall): the database exists, the seed is not used, and a day
   added in between is still there.
3. A damaged seed: ignored, no database is left behind, the app would download itself.
"""

import logging
import sys
import tempfile
from datetime import date
from pathlib import Path

from aexapp.datasource import DataSource
from aexapp.instruments import load_instruments
from aexapp.repository import PriceRepository, PriceRow
from aexapp.seed import build_seed, install_seed


class MadeUpSource(DataSource):
    """A data source with three invented days per instrument."""

    name = "made-up"

    def fetch_daily(self, symbol, start, end):
        """Return three days of invented prices.

        :returns: Price rows.
        """
        return [PriceRow(symbol, date(2026, 12, d), 10, 11, 9, 10.5, 10.5, 100)
                for d in (21, 22, 23)]


def describe(path: Path) -> str:
    """Summarise a database through the repository.

    :param path: The database file.
    :returns: For example ``"26 instruments, 144,523 daily rows, latest day 2026-12-24"``.
    """
    repo = PriceRepository.at_path(path)
    try:
        symbols = [i.symbol for i in repo.get_instruments()]
        rows = len(repo.get_prices(symbols))
        latest = repo.get_latest_date()
        return f"{len(symbols)} instruments, {rows:,} daily rows, latest day {latest}"
    finally:
        repo.close()


def main(seed_file: str | None) -> int:
    """Play out the three start-up situations.

    :param seed_file: A real seed file, or ``None`` to make a small one.
    :returns: Process exit code.
    """
    logging.disable(logging.CRITICAL)  # the app logs the damaged-seed problem; keep output short
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        if seed_file:
            seed = Path(seed_file)
        else:
            seed = tmp_path / "seed" / "prices.db"
            build_seed(seed, MadeUpSource(), load_instruments()[:5], pause=0)
        print(f"Seed {seed.name}: {seed.stat().st_size / 1e6:.2f} MB, {describe(seed)}")

        data = tmp_path / "user-data" / "prices.db"
        print("\n1. First start (no database yet)")
        print(f"   install_seed -> {install_seed(data, seed)}")
        print(f"   database now: {describe(data)}")

        repo = PriceRepository.at_path(data)
        symbol = repo.get_instruments()[0].symbol
        repo.upsert_prices([PriceRow(symbol, date(2027, 1, 4), 1, 2, 0.5, 1.5, 1.5, 10)])
        repo.close()
        print("\n2. Second start / reinstall (database exists; a new day was added meanwhile)")
        print(f"   install_seed -> {install_seed(data, seed)}")
        print(f"   database still: {describe(data)}")

        damaged = tmp_path / "damaged.db"
        damaged.write_bytes(b"this is not a database" * 100)
        fresh = tmp_path / "other-user" / "prices.db"
        print("\n3. Damaged seed")
        print(f"   install_seed -> {install_seed(fresh, damaged)}; "
              f"database created: {fresh.exists()} (the app would download its history)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else None))
