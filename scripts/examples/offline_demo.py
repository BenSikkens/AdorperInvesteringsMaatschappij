"""Demonstrate offline and failure behaviour (task 11).

Run from the project root::

    .venv/bin/python scripts/examples/offline_demo.py

1. An update while online records a successful update.
2. The same app started again with no internet (simulated) still has its
   stored data and says "Data source unavailable" with the date of the last
   successful update. It does not wait for every instrument to time out.
3. A first start with no internet and no stored data.

The first step needs an internet connection; the offline cases are simulated
by a data source that fails like a lost connection. Uses a temporary database.
"""

import tempfile
from pathlib import Path

from aexapp.datasource import YahooDataSource
from aexapp.refresh import refresh
from aexapp.repository import Instrument, PriceRepository

INSTRUMENTS = [
    Instrument("^AEX", "AEX Index", "index"),
    Instrument("ASML.AS", "ASML Holding"),
    Instrument("SHELL.AS", "Shell"),
    Instrument("INGA.AS", "ING Groep"),
    Instrument("UNA.AS", "Unilever"),
]


def offline_source() -> YahooDataSource:
    """Return a Yahoo source whose requests fail like a lost internet connection."""

    def no_network(symbol, start, end):
        print(f"      (trying {symbol} ... no connection)")
        raise ConnectionError("Network is unreachable")

    return YahooDataSource(no_network)


def show(result) -> None:
    """Print the outcome of a refresh as the user would see it.

    :param result: The :class:`aexapp.refresh.RefreshResult`.
    """
    print(f"   Status : {result.status.value}")
    print(f"   Banner : {result.message}")
    failed = result.report.failed if result.report else []
    skipped = [r.symbol for r in failed if "skipped" in r.error]
    if skipped:
        print(f"   Skipped without trying: {', '.join(skipped)}")


def main(tmp: Path) -> None:
    """Run the three scenarios.

    :param tmp: Directory for the temporary databases.
    """
    repo = PriceRepository.at_path(tmp / "app.db")

    print("1. Online start: update succeeds")
    show(refresh(YahooDataSource(), repo, INSTRUMENTS, pause=0.2))
    print(f"   Stored data up to {repo.get_latest_date()}, last update {repo.get_last_update()}")

    print("\n2. Next start with no internet: stored data stays usable")
    show(refresh(offline_source(), repo, INSTRUMENTS, pause=0))
    print(f"   Stored prices still readable: {len(repo.get_prices(['ASML.AS']))} days of ASML.AS")
    repo.close()

    print("\n3. First start with no internet and nothing stored")
    empty = PriceRepository.at_path(tmp / "empty.db")
    show(refresh(offline_source(), empty, INSTRUMENTS, pause=0))
    empty.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        main(Path(directory))
