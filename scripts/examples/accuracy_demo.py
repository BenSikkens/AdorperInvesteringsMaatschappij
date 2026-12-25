"""Demonstrate the data accuracy check (task 22).

Run from the project root::

    .venv/bin/python scripts/examples/accuracy_demo.py

Works offline. It builds a small temporary database with STAND-IN closes (not
real prices), then shows the two commands you use for the real spot-check
against live.euronext.com (see docs/data-verification.md):

1. ``python -m aexapp.checks latest`` prints the newest stored closes, which you
   read next to the values on live.euronext.com.
2. ``python -m aexapp.checks compare FILE --stored`` compares the stored closes
   with a CSV of Euronext values you typed in. Here one value is wrong on
   purpose, to show a difference.

With your real data, leave out ``--db`` so the commands use the app's database.
"""

import tempfile
from datetime import date
from pathlib import Path

from aexapp import checks
from aexapp.repository import Instrument, PriceRepository, PriceRow


def main(folder: Path) -> None:
    """Build the stand-in database and run both commands.

    :param folder: Directory for the temporary database and reference file.
    """
    db = folder / "stored.db"
    repo = PriceRepository.at_path(db)
    repo.upsert_instruments([
        Instrument("^AEX", "AEX Index", "index"), Instrument("ASML.AS", "ASML Holding"),
    ])
    repo.upsert_prices(
        [PriceRow("^AEX", date(2026, 12, d), 1, 1, 1, 1100.0 + d, 1, 0) for d in range(14, 19)]
        + [PriceRow("ASML.AS", date(2026, 12, d), 1, 1, 1, 1300.0 + d, 1, 1) for d in range(14, 19)]
    )
    repo.close()

    print("$ python -m aexapp.checks latest --days 3 --db stored.db\n")
    checks.main(["latest", "--days", "3", "--db", str(db)])

    reference = folder / "euronext.csv"
    reference.write_text(
        "symbol,date,close\n^AEX,2026-12-18,1118.00\nASML.AS,2026-12-17,1317.00\n"
        "ASML.AS,2026-12-16,1399.00\n",  # the last value is wrong on purpose
        encoding="utf-8",
    )
    print("\n$ python -m aexapp.checks compare euronext.csv --stored --db stored.db\n")
    code = checks.main(["compare", str(reference), "--stored", "--db", str(db)])
    print(f"\nexit code {code} (1 means at least one close differs)")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        main(Path(tmp))
