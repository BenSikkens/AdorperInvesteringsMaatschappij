"""Demonstrate the watchlist table (task 13).

Run from the project root::

    .venv/bin/python scripts/examples/watchlist_demo.py [screenshot.png]

Downloads the history of the first eight instruments into a temporary
database, builds the watchlist, prints it sorted by change and saves a picture
of the window (default ``watchlist.png`` in the current folder). Runs without a
display by using Qt's offscreen platform. Needs an internet connection.
"""

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.datasource import YahooDataSource  # noqa: E402
from aexapp.history import update_history  # noqa: E402
from aexapp.instruments import load_instruments  # noqa: E402
from aexapp.repository import PriceRepository  # noqa: E402
from aexapp.ui.main_window import MainWindow  # noqa: E402
from aexapp.watchlist import build_watchlist  # noqa: E402


def main(db_path: Path, picture: Path) -> int:
    """Fill a database, show the watchlist and save a picture of it.

    :param db_path: SQLite file to create.
    :param picture: PNG file to write.
    :returns: Process exit code.
    """
    _app = QApplication(sys.argv)  # must stay alive while widgets exist
    instruments = load_instruments()[:8]
    repo = PriceRepository.at_path(db_path)
    repo.upsert_instruments(instruments)
    update_history(YahooDataSource(), repo, instruments, pause=0.5)

    window = MainWindow(lambda: build_watchlist(repo))
    window.show()
    window.reload()
    window.table.sortByColumn(3, Qt.DescendingOrder)
    print(f"{'Name':<20}{'Symbol':<10}{'Last close':>12}  {'Change':<10}{'3 months':<22}"
          f"{'52w high':>10}{'52w low':>10}{'Drawdown':>10}  Date")
    for row in range(window.proxy.rowCount()):
        cells = [window.proxy.index(row, col).data() for col in range(9)]
        trend = window.proxy.index(row, 4).data(Qt.ToolTipRole).replace("Last ", "")
        print(f"{cells[0]:<20}{cells[1]:<10}{cells[2]:>12}  {cells[3]:<10}{trend:<22}"
              f"{cells[5]:>10}{cells[6]:>10}{cells[7]:>10}  {cells[8]}")
    print(window.as_of_label.text())
    window.grab().save(str(picture))
    print(f"Picture saved to {picture}")
    repo.close()
    return 0


if __name__ == "__main__":
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "watchlist.png")
    with tempfile.TemporaryDirectory() as tmp:
        raise SystemExit(main(Path(tmp) / "watchlist.db", target))
