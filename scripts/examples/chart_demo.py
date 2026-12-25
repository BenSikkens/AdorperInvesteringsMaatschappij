"""Demonstrate the candlestick chart with volume (task 16).

Run from the project root::

    .venv/bin/python scripts/examples/chart_demo.py [picture.png]

Downloads the full history of ASML into a temporary database, opens its chart
window (offscreen, no display needed), times how long the full history takes to
draw, prints the hover text of the first and last day, and saves a picture of the
window (default ``chart.png``) showing the last year. It also steps through the range
buttons (1M, 3M, 6M, 1Y, 5Y, Max) and prints the period each one shows.
Needs an internet connection.
To open the same chart by hand, run ``python -m aexapp`` and double-click a row.
"""

import os
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import RANGES  # noqa: E402
from aexapp.datasource import YahooDataSource  # noqa: E402
from aexapp.history import load_history  # noqa: E402
from aexapp.repository import Instrument, PriceRepository  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402

ASML = Instrument("ASML.AS", "ASML Holding")


def main(db_path: Path, picture: Path) -> int:
    """Load ASML, open its chart and save a picture.

    :param db_path: SQLite file to create.
    :param picture: PNG file to write.
    :returns: Process exit code.
    """
    _app = QApplication(sys.argv[:1])  # must stay alive while widgets exist
    repo = PriceRepository.at_path(db_path)
    repo.upsert_instruments([ASML])
    load_history(YahooDataSource(), repo, [ASML])
    rows = repo.get_prices([ASML.symbol])
    print(f"{len(rows)} daily rows, {rows[0].date} to {rows[-1].date}")

    started = time.perf_counter()
    window = ChartWindow(ASML.symbol, ASML.name, rows)
    window.show()
    window.show_range(window.bars.x[0], window.bars.x[-1])  # the whole history
    _app.processEvents()
    print(f"Chart of the full history drawn in {time.perf_counter() - started:.2f} s")

    for label, i in (("first day", 0), ("last day", len(window.bars) - 1)):
        window.show_bar(i)
        print(f"Hover on {label}: {window.readout.text()}")

    for label in RANGES:
        window.select_range(label)
        left, right = window.price_plot.viewRange()[0]
        first = datetime.fromtimestamp(left + 86400, UTC).date()
        last = datetime.fromtimestamp(right - 86400, UTC).date()
        print(f"Range {label:>3}: {first} to {last}")
    window.select_range("1Y")
    window.show_bar(len(window.bars) - 1)
    _app.processEvents()
    window.grab().save(str(picture))
    print(f"Picture (last year) saved to {picture}")
    repo.close()
    return 0


if __name__ == "__main__":
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "chart.png")
    with tempfile.TemporaryDirectory() as tmp:
        raise SystemExit(main(Path(tmp) / "chart.db", target))
