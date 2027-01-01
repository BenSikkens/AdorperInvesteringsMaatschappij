"""Demonstrate the incremental update (task 10).

Run from the project root::

    .venv/bin/python scripts/examples/update_demo.py [DATABASE_FILE]

The script first loads history up to 30 days ago, which imitates an app that
has not been started for a month. It then runs the update that happens when
the app starts, and runs it a second time to show that nothing changes.
Needs an internet connection; uses a temporary database by default.
"""

import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

from aexapp.datasource import YahooDataSource
from aexapp.history import format_report, load_history, update_history
from aexapp.repository import Instrument, PriceRepository

INSTRUMENTS = [
    Instrument("^AEX", "AEX Index", "index"),
    Instrument("ASML.AS", "ASML Holding"),
    Instrument("SHELL.AS", "Shell"),
]


def show(done, total, symbol, result):
    """Print one progress line per instrument.

    :param done: Instruments completed so far.
    :param total: Instruments to update.
    :param symbol: Instrument being processed.
    :param result: ``None`` before the fetch, the outcome after it.
    """
    if result is None:
        return  # several are fetched at once, so a line is printed when one is done
    outcome = (f"{result.rows} days ({result.new_rows} new)" if result.ok
               else f"FAILED ({result.error})")
    print(f"[{done}/{total}] {symbol} ... {outcome}")


def main(db_path: Path) -> None:
    """Run the three steps and print what happened.

    :param db_path: SQLite file to create (an existing file is reused).
    """
    repo = PriceRepository.at_path(db_path)
    source = YahooDataSource()
    month_ago = date.today() - timedelta(days=30)

    print(f"1. Initial load up to {month_ago} (the app was last used a month ago)")
    load_history(source, repo, INSTRUMENTS, end=month_ago, progress=show)
    print(f"   last stored day for ^AEX: {repo.get_last_date('^AEX')}")

    print("\n2. Update on app start: only the missing days are requested")
    report = update_history(source, repo, INSTRUMENTS, progress=show)
    print("  ", format_report(report).splitlines()[0])
    print(f"   last stored day for ^AEX: {repo.get_last_date('^AEX')}")

    print("\n3. Update again right away: nothing new")
    report = update_history(source, repo, INSTRUMENTS, progress=show)
    print("  ", format_report(report).splitlines()[0])
    repo.close()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        main(Path(sys.argv[1]))
    else:
        with tempfile.TemporaryDirectory() as tmp:
            main(Path(tmp) / "update.db")
