"""Demonstrate logging (task 34): technical details go to the log, plain words to the user.

Run from the project root::

    .venv/bin/python scripts/examples/logging_demo.py [LOG_LEVEL]

It simulates a lost connection and an unknown ticker, prints what the user
would see, then prints the log file written for the same events. Uses a
temporary database and log file. ``LOG_LEVEL`` is DEBUG, INFO (default),
WARNING or ERROR. No internet connection is needed.
"""

import sys
import tempfile
from datetime import date
from pathlib import Path

from aexapp.datasource import YahooDataSource
from aexapp.logsetup import configure_logging, shutdown_logging
from aexapp.refresh import refresh
from aexapp.repository import Instrument, PriceRepository

INSTRUMENTS = [Instrument("ASML.AS", "ASML Holding"), Instrument("SHELL.AS", "Shell")]


def main(level: str, tmp: Path) -> None:
    """Run the failing refresh and show the user message and the log.

    :param level: Log level name.
    :param tmp: Directory for the temporary database and log.
    """
    log_path = configure_logging(level, tmp / "aexapp.log")
    repo = PriceRepository.at_path(tmp / "demo.db")

    def no_network(symbol, start, end):
        raise ConnectionError("Network is unreachable")

    result = refresh(
        YahooDataSource(no_network), repo, INSTRUMENTS, end=date(2026, 12, 23), pause=0
    )
    print("What the user sees:")
    print(f"  {result.message}")
    repo.close()
    shutdown_logging()

    print(f"\nWhat the log file contains (level {level}):")
    for line in log_path.read_text(encoding="utf-8").splitlines():
        print(f"  {line}")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        main(sys.argv[1] if len(sys.argv) > 1 else "INFO", Path(directory))
