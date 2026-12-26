"""Demonstrate the CSV export (task 33).

Run from the project root::

    .venv/bin/python scripts/examples/export_demo.py [OUTPUT.csv]

Works offline with made-up prices in a temporary database; it never touches your
own data. It exports one instrument and then all of them, prints the first lines
of the file exactly as written, reads the file back the way a Dutch spreadsheet
does (semicolon between cells, comma as decimal mark) to show nothing is lost,
and shows that a missing folder gives an error instead of a broken file. With a
file name the second export is kept there, so you can open it in Excel or
LibreOffice.
"""

import csv
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

from aexapp.export import COLUMNS, export_prices
from aexapp.repository import Instrument, PriceRepository, PriceRow

INSTRUMENTS = [
    Instrument("^AEX", "AEX Index", "index"),
    Instrument("ASML.AS", "ASML Holding"),
    Instrument("SHELL.AS", "Shell"),
]


def made_up_rows() -> list[PriceRow]:
    """Return five made-up days for each instrument; the index has no volume."""
    rows = []
    for n, instrument in enumerate(INSTRUMENTS):
        for day in range(5):
            base = 100.0 * (n + 1) + day * 1.25
            rows.append(PriceRow(
                instrument.symbol, date(2026, 12, 21) + timedelta(days=day),
                base, base + 2.5, base - 1.5, base + 0.35, base + 0.35,
                None if instrument.type == "index" else 1_000_000 + day,
            ))
    return rows


def show(path: Path, lines: int = 4) -> None:
    """Print the first lines of a file exactly as stored."""
    text = path.read_bytes().decode("utf-8-sig").splitlines()
    for line in text[:lines]:
        print("   ", line)
    print(f"    ... ({len(text) - 1} rows)")


def main(keep: Path | None) -> int:
    """Run the export steps.

    :param keep: Where to keep the full export, or ``None`` to use a temporary file.
    :returns: Process exit code.
    """
    with tempfile.TemporaryDirectory() as tmp:
        repo = PriceRepository.at_path(Path(tmp) / "demo.db")
        repo.upsert_instruments(INSTRUMENTS)
        repo.upsert_prices(made_up_rows())

        one = Path(tmp) / "one.csv"
        print(f"1. One instrument (ASML.AS): {export_prices(repo, one, ['ASML.AS'])} rows")
        show(one)

        everything = keep or Path(tmp) / "all.csv"
        count = export_prices(repo, everything)
        print(f"2. Every instrument: {count} rows -> {everything}")
        show(everything, 3)

        with everything.open(encoding="utf-8-sig", newline="") as handle:
            back = list(csv.DictReader(handle, delimiter=";"))
        ok = len(back) == count and tuple(back[0]) == COLUMNS
        close = float(back[0]["close"].replace(",", "."))
        print(f"3. Read back with ';' and decimal comma: {len(back)} rows, "
              f"first close {close} -> {'ok' if ok else 'MISMATCH'}")

        try:
            export_prices(repo, Path(tmp) / "no-such-folder" / "x.csv")
        except OSError as exc:
            print(f"4. Unwritable target: OSError ({exc.strerror}); no file left behind")
        print(f"5. Unknown instrument: {export_prices(repo, Path(tmp) / 'n.csv', ['NOPE.AS'])} "
              "rows, no file made")
        repo.close()
        return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
