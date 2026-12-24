"""Demonstrate the closing-price comparison (task 2).

Run from the project root::

    .venv/bin/python scripts/examples/compare_demo.py

The real use is to compare our closes with values copied from live.euronext.com
(see docs/data-verification.md). This demo has no Euronext values, so it builds
a stand-in reference file from our own ^AEX closes with one value changed, to
show what a match and a difference look like. The values in the file
are NOT from Euronext. Needs an internet connection.
"""

import tempfile
from datetime import date, timedelta
from pathlib import Path

from aexapp.checks import compare_closes, format_comparison, load_reference_closes
from aexapp.datasource import YahooDataSource


def main(folder: Path) -> None:
    """Fetch recent closes, write a reference file with one wrong value, compare.

    :param folder: Directory for the temporary reference file.
    """
    rows = YahooDataSource().fetch_daily("^AEX", date.today() - timedelta(days=14), date.today())
    last_five = rows[-5:]
    reference = folder / "reference.csv"
    lines = ["symbol,date,close"]
    for n, row in enumerate(last_five):
        value = row.close + (1.5 if n == 2 else 0.0)  # one deliberately different value
        lines.append(f"^AEX,{row.date.isoformat()},{value:.2f}")
    reference.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Reference file ({reference.name}):")
    print(reference.read_text(encoding="utf-8"))

    results = compare_closes(rows, load_reference_closes(reference))
    print(format_comparison(results))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        main(Path(directory))
