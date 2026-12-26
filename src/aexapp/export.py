"""Export stored prices to a CSV file you can open in a spreadsheet.

The format follows European conventions, so it opens correctly in Excel and
LibreOffice on a Dutch system:

- the separator is a semicolon (``;``) and the decimal mark a comma (``,``);
- dates are ISO ``YYYY-MM-DD``, which no locale reads wrongly;
- the file is UTF-8 with a byte order mark, which Excel on Windows needs to read
  non-ASCII characters (the symbols are plain ASCII, so this is only a precaution);
- one row per instrument and day, with the columns :data:`COLUMNS`; an empty
  volume (indices) is an empty cell.

Prices keep up to six decimals. The export reads the stored prices only, so it
works offline.
"""

from __future__ import annotations

import csv
import logging
import os
from collections.abc import Iterable, Sequence
from pathlib import Path

from aexapp.repository import PriceRepository, PriceRow

log = logging.getLogger(__name__)

#: The CSV columns, in order.
COLUMNS = ("symbol", "date", "open", "high", "low", "close", "adj_close", "volume")

#: Separator between cells; the decimal mark is a comma, so it cannot be a comma.
DELIMITER = ";"

#: Decimals kept in prices.
DECIMALS = 6


def format_number(value: float | None) -> str:
    """Format a price with a decimal comma and no trailing zeros.

    :param value: The price, or ``None`` for an empty cell.
    :returns: For example ``"101,35"``, ``"100"`` or ``""``.
    """
    if value is None:
        return ""
    text = f"{value:.{DECIMALS}f}".rstrip("0").rstrip(".")
    return text.replace(".", ",") if text not in ("-0", "") else "0"


def csv_row(row: PriceRow) -> list[str]:
    """Turn one price row into the cells of a CSV line.

    :param row: The stored price row.
    :returns: Cells in the order of :data:`COLUMNS`.
    """
    return [
        row.symbol,
        row.date.isoformat(),
        format_number(row.open),
        format_number(row.high),
        format_number(row.low),
        format_number(row.close),
        format_number(row.adj_close),
        "" if row.volume is None else str(row.volume),
    ]


def write_prices_csv(rows: Iterable[PriceRow], path: Path) -> int:
    """Write price rows to a CSV file, replacing it only when complete.

    The data goes to a temporary file next to ``path`` first, so a failure halfway
    never leaves a broken file in place of a good one.

    :param rows: Rows to write, in the order they should appear.
    :param path: The file to write.
    :returns: The number of data rows written.
    :raises OSError: If the file cannot be written.
    """
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    count = 0
    try:
        with tmp.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle, delimiter=DELIMITER, lineterminator="\r\n")
            writer.writerow(COLUMNS)
            for row in rows:
                writer.writerow(csv_row(row))
                count += 1
        os.replace(tmp, path)
    except OSError:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            log.warning("Could not remove the temporary export file %s", tmp)
        raise
    log.info("Exported %d price rows to %s", count, path)
    return count


def export_prices(
    repo: PriceRepository, path: Path, symbols: Sequence[str] | None = None
) -> int:
    """Export stored prices of some or all instruments to a CSV file.

    Nothing is written when there are no prices to export.

    :param repo: Where the prices are stored.
    :param path: The CSV file to write.
    :param symbols: The instruments to export, or ``None`` for every instrument.
    :returns: The number of data rows written (``0`` means no file was made).
    :raises OSError: If the file cannot be written.
    """
    chosen = [i.symbol for i in repo.get_instruments()] if symbols is None else list(symbols)
    rows = repo.get_prices(chosen)
    if not rows:
        return 0
    return write_prices_csv(rows, path)
