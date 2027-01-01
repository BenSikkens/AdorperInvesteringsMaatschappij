"""Demonstrate the initial history load (task 9) with progress and a failure report.

Run from the project root::

    .venv/bin/python scripts/examples/history_demo.py [DATABASE_FILE]

Loads the full history of three real instruments plus one invalid ticker, to
show progress per instrument and that a failure does not stop the others.
Without an argument a temporary database is used. Needs an internet connection.
"""

import sys
import tempfile
from pathlib import Path

from aexapp.datasource import YahooDataSource
from aexapp.history import InstrumentResult, format_report, load_history
from aexapp.repository import Instrument, PriceRepository

INSTRUMENTS = [
    Instrument("^AEX", "AEX Index", "index"),
    Instrument("ASML.AS", "ASML Holding"),
    Instrument("NOPE123.AS", "Does not exist"),
    Instrument("SHELL.AS", "Shell"),
]


def show(done: int, total: int, symbol: str, result: InstrumentResult | None) -> None:
    """Print one progress line per instrument.

    :param done: Instruments completed so far.
    :param total: Instruments to load.
    :param symbol: Instrument being processed.
    :param result: ``None`` before the fetch, the outcome after it.
    """
    if result is None:
        return  # several are fetched at once, so a line is printed when one is done
    outcome = f"{result.rows} days" if result.ok else f"FAILED ({result.error})"
    print(f"[{done}/{total}] {symbol} ... {outcome}")


def main(db_path: Path) -> None:
    """Load the example instruments and print the report and stored ranges.

    :param db_path: SQLite file to create (an existing file is reused).
    """
    repo = PriceRepository.at_path(db_path)
    report = load_history(YahooDataSource(), repo, INSTRUMENTS, progress=show)
    print()
    print(format_report(report))
    print()
    for result in report.succeeded:
        prices = repo.get_prices([result.symbol])
        print(f"{result.symbol:9} {prices[0].date} .. {prices[-1].date}  ({len(prices)} rows)")
    repo.close()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        main(Path(sys.argv[1]))
    else:
        with tempfile.TemporaryDirectory() as tmp:
            main(Path(tmp) / "history.db")
