"""Demonstrate non-trading days and restated history (task 12).

Run from the project root::

    .venv/bin/python scripts/examples/restatement_demo.py

Works offline with a stand-in data source. Three situations are shown:

1. An update on a Sunday: the market is closed, nothing is new and that is not an error.
2. An update after a stock split: Yahoo restates every older price, the update notices
   that the days it fetched again differ from the stored ones and reloads the whole
   history of that instrument.
3. The same update again: nothing changed, so nothing is reloaded.
"""

import tempfile
from datetime import date, timedelta
from pathlib import Path

from aexapp.datasource import DataSource, EmptyResultError
from aexapp.history import EARLIEST_DATE, update_history
from aexapp.repository import Instrument, PriceRepository, PriceRow

INSTRUMENT = Instrument("DEMO.AS", "Demo Company")
FIRST_DAY = date(2026, 12, 1)  # a Tuesday


class StandInSource(DataSource):
    """Serves weekdays only; ``factor`` rescales every price, like a split does.

    :param last_day: Newest day the source has.
    :param factor: Multiplier for all prices, 1.0 until a "split" happens.
    """

    name = "stand-in"

    def __init__(self, last_day: date, factor: float = 1.0) -> None:
        """Store the newest day and the price factor."""
        self.last_day = last_day
        self.factor = factor
        self.requests: list[tuple[date, date]] = []

    def fetch_daily(self, symbol: str, start: date, end: date) -> list[PriceRow]:
        """Return the weekdays in range, or raise ``EmptyResultError`` if there are none."""
        self.requests.append((start, end))
        rows = []
        day = max(start, FIRST_DAY)
        while day <= min(end, self.last_day):
            if day.weekday() < 5:
                price = (100.0 + (day - FIRST_DAY).days) * self.factor
                rows.append(PriceRow(symbol, day, price, price, price, price, price, 1000))
            day += timedelta(days=1)
        if not rows:
            raise EmptyResultError("no trading days in this range")
        return rows


def update(repo: PriceRepository, source: StandInSource, today: date) -> None:
    """Run one update as the app does at start and print what happened.

    :param repo: Where prices are stored.
    :param source: The stand-in data source.
    :param today: The day the update runs.
    """
    report = update_history(source, repo, [INSTRUMENT], end=today, pause=0)
    result = report.results[0]
    state = "FAILED: " + str(result.error) if result.error else "ok"
    print(f"  {state}; {result.rows} rows fetched, {result.new_rows} new, "
          f"history reloaded: {result.restated}")
    print(f"  requests: {[(str(a), str(b)) for a, b in source.requests]}")
    source.requests.clear()


def main(db_path: Path) -> None:
    """Run the three situations on a fresh database.

    :param db_path: SQLite file to create.
    """
    repo = PriceRepository.at_path(db_path)
    friday, sunday, monday = date(2026, 12, 4), date(2026, 12, 6), date(2026, 12, 7)
    print(f"Load history up to Friday {friday} (first start; asks from {EARLIEST_DATE}):")
    update(repo, StandInSource(friday), friday)

    print(f"\n1. Update on Sunday {sunday}: the market is closed.")
    update(repo, StandInSource(friday), sunday)
    print(f"  last stored day is still {repo.get_last_date(INSTRUMENT.symbol)}")

    print(f"\n2. Update on Monday {monday} after a 2-for-1 split (all prices halve).")
    before = repo.get_prices([INSTRUMENT.symbol], FIRST_DAY, FIRST_DAY)[0].close
    split = StandInSource(monday, factor=0.5)
    update(repo, split, monday)
    after = repo.get_prices([INSTRUMENT.symbol], FIRST_DAY, FIRST_DAY)[0].close
    print(f"  close of {FIRST_DAY}: {before} -> {after} (older days were corrected too)")

    print("\n3. The same update again: nothing changed.")
    update(repo, StandInSource(monday, factor=0.5), monday)
    repo.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        main(Path(tmp) / "restatement.db")
