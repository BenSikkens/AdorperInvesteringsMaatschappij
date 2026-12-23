"""Demonstrate the instrument list, Yahoo data source and price repository.

Run from the project root::

    .venv/bin/python scripts/examples/demo.py [DATABASE_FILE]

Without an argument a temporary database is used, so your real data in
the per-user data folder is never touched. Needs an internet connection.
"""

import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

from aexapp.datasource import DataSourceError, YahooDataSource
from aexapp.instruments import load_instruments
from aexapp.repository import PriceRepository

SYMBOLS = ["^AEX", "ASML.AS", "SHELL.AS", "ARGX.BR"]


def main(db_path: Path) -> None:
    """Load instruments, fetch a few symbols, store and query them.

    :param db_path: SQLite file to create (an existing file is reused).
    """
    repo = PriceRepository.at_path(db_path)
    print(f"Database: {db_path}")

    instruments = load_instruments()
    repo.upsert_instruments(instruments)
    print(f"1. Stored {len(instruments)} instruments from the bundled CSV")

    source = YahooDataSource()
    end, start = date.today(), date.today() - timedelta(days=14)
    print(f"2. Fetching {start} to {end} from {source.name}")
    for symbol in SYMBOLS:
        try:
            rows = source.fetch_daily(symbol, start, end)
        except DataSourceError as exc:
            print(f"   {symbol:9} FAILED: {type(exc).__name__}: {exc}")
            continue
        repo.upsert_prices(rows)
        print(f"   {symbol:9} {len(rows)} days stored")

    print("3. Last 5 stored days per symbol")
    print(
        f"   {'symbol':9} {'date':10} {'open':>9} {'high':>9} {'low':>9} "
        f"{'close':>9} {'volume':>10}"
    )
    for symbol in SYMBOLS:
        for r in repo.get_prices([symbol])[-5:]:
            print(
                f"   {r.symbol:9} {r.date} {r.open:9.2f} {r.high:9.2f} {r.low:9.2f} "
                f"{r.close:9.2f} {r.volume or 0:10}"
            )
    print(f"4. Last stored date for ^AEX: {repo.get_last_date('^AEX')}")
    repo.close()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        main(Path(sys.argv[1]))
    else:
        with tempfile.TemporaryDirectory() as tmp:
            main(Path(tmp) / "demo.db")
