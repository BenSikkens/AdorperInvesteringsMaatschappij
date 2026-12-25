"""Demonstrate the comparison chart, rebased to 100 (task 18).

Run from the project root::

    .venv/bin/python scripts/examples/compare_chart_demo.py [picture.png]

Downloads the full history of the AEX, ASML, Shell and Adyen into a temporary
database, opens the comparison window (offscreen, no display needed), prints for
each range button the day on which all lines start at 100 and where each line
ends, and saves a picture of the window (default ``compare.png``). Needs an
internet connection. By hand: run ``python -m aexapp``, Ctrl-click several rows
and press "Compare selected".
"""

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import RANGES  # noqa: E402
from aexapp.datasource import YahooDataSource  # noqa: E402
from aexapp.history import load_history  # noqa: E402
from aexapp.repository import Instrument, PriceRepository  # noqa: E402
from aexapp.ui.compare_window import CompareWindow  # noqa: E402

INSTRUMENTS = [
    Instrument("^AEX", "AEX Index", "index"),
    Instrument("ASML.AS", "ASML Holding"),
    Instrument("SHELL.AS", "Shell"),
    Instrument("ADYEN.AS", "Adyen"),
]


def main(db_path: Path, picture: Path) -> int:
    """Load the instruments, open the comparison and save a picture.

    :param db_path: SQLite file to create.
    :param picture: PNG file to write.
    :returns: Process exit code.
    """
    _app = QApplication(sys.argv[:1])  # must stay alive while widgets exist
    repo = PriceRepository.at_path(db_path)
    repo.upsert_instruments(INSTRUMENTS)
    load_history(YahooDataSource(), repo, INSTRUMENTS, pause=0.5)
    series = [(i.symbol, i.name, repo.get_prices([i.symbol])) for i in INSTRUMENTS]

    window = CompareWindow(series)
    window.show()
    for label in RANGES:
        window.select_range(label)
        first = window.lines[0]
        ends = "  ".join(f"{line.symbol} {line.values[-1]:.1f}" for line in window.lines)
        print(f"{label:>3}: all start at 100 on {first.dates[0]}; end values: {ends}")
    window.select_range("1Y")
    _app.processEvents()
    window.grab().save(str(picture))
    print(f"Picture (1Y) saved to {picture}")
    repo.close()
    return 0


if __name__ == "__main__":
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "compare.png")
    with tempfile.TemporaryDirectory() as tmp:
        raise SystemExit(main(Path(tmp) / "compare.db", target))
