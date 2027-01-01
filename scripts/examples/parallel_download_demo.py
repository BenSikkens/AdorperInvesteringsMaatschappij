"""Download several instruments at the same time (task 91).

Run from the project root::

    .venv/bin/python scripts/examples/parallel_download_demo.py

It works offline with a pretend source that takes a second to answer, and keeps nothing.
It downloads 40 instruments one at a time and four at a time, then shows what happens when
the source says there are too many requests. It takes about a minute.
"""

from __future__ import annotations

import tempfile
import time
from datetime import date
from pathlib import Path

from aexapp.datasource import DataSource, RateLimitedError
from aexapp.history import load_history
from aexapp.refresh import refresh
from aexapp.repository import Instrument, PriceRepository, PriceRow


class SlowSource(DataSource):
    """A pretend provider.

    :param delay: Seconds each answer takes.
    :param refuse: Symbols that are refused once for too many requests.
    """

    name = "pretend"

    def __init__(self, delay: float, refuse: tuple[str, ...] = ()) -> None:
        """Remember how slow to be and whom to refuse."""
        self.delay = delay
        self.refuse = set(refuse)

    def fetch_daily(self, symbol: str, start: date, end: date) -> list[PriceRow]:
        """Answer with one day of prices."""
        time.sleep(self.delay)
        if symbol in self.refuse:
            self.refuse.discard(symbol)
            raise RateLimitedError("too many requests")
        return [PriceRow(symbol, end, 10, 11, 9, 10, 10, 100)]


def instruments(count: int) -> list[Instrument]:
    """Make up some stocks.

    :param count: How many.
    :returns: The instruments.
    """
    return [Instrument(f"S{n:02}.AS", f"Stock {n}", "stock", "EUR") for n in range(count)]


def main() -> None:
    """Time both ways and show a refusal."""
    with tempfile.TemporaryDirectory() as folder:
        for workers in (1, 4):
            repo = PriceRepository.at_path(Path(folder) / f"{workers}.db")
            start = time.perf_counter()
            report = load_history(SlowSource(1.0), repo, instruments(40), workers=workers)
            print(f"{workers} at a time: {len(report.succeeded)} instruments in "
                  f"{time.perf_counter() - start:.1f} s")
            repo.close()
        repo = PriceRepository.at_path(Path(folder) / "limited.db")
        start = time.perf_counter()
        result = refresh(SlowSource(0.1, refuse=("S02.AS",)), repo, instruments(8),
                         rate_limit_wait=2.0)
        print(f"Refused once: waited and tried again ({time.perf_counter() - start:.1f} s, "
              f"the app waits 30 s): {result.message}")
        repo.close()


if __name__ == "__main__":
    main()
