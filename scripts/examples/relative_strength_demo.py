"""Demonstrate relative strength against the AEX (task 52).

Run from the project root::

    .venv/bin/python scripts/examples/relative_strength_demo.py [PICTURE_PREFIX]

Works offline with made-up prices in a temporary database; it never touches your
own data. Over the year the AEX rises about 13%, "Leader" more than doubles and
"Laggard" rises about 10%, so the table shows Leader far above the AEX and Laggard
slightly below it even though both went up. "Newcomer" has only ten days of history
and shows dashes.
The script prints the watchlist columns "vs AEX 1M/3M/1Y", checks one figure by
hand, then opens the comparison chart with the relative strength panel on and prints
where each line ends. With a prefix it saves ``<prefix>-table.png`` and
``<prefix>-chart.png``. Runs without a display by using Qt's offscreen platform.
"""

import os
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.repository import Instrument, PriceRepository, PriceRow  # noqa: E402
from aexapp.ui.compare_window import CompareWindow  # noqa: E402
from aexapp.ui.main_window import MainWindow  # noqa: E402
from aexapp.watchlist import build_watchlist  # noqa: E402

LAST = date(2026, 12, 24)
DAYS = 400


def closes_for(name: str) -> list[float]:
    """Return made-up daily closes (oldest first, one per day) for an instrument."""
    t = np.linspace(0, 1, DAYS)
    wiggle = 1 + 0.01 * np.sin(np.arange(DAYS) / 5)
    if name == "AEX":
        return list(900 + 120 * t * wiggle)
    if name == "LEADER":
        return list(50 + 80 * t**2 * wiggle)
    if name == "LAGGARD":
        return list(40 + 4 * t * wiggle)
    return [20 + i * 0.2 for i in range(10)]          # NEWCOMER: ten days only


def main(prefix: Path | None) -> int:
    """Build the made-up database, show the table columns and the chart panel.

    :param prefix: Start of the picture file names, or ``None`` for no pictures.
    :returns: Process exit code.
    """
    app = QApplication.instance() or QApplication(sys.argv[:1])
    with tempfile.TemporaryDirectory() as tmp:
        repo = PriceRepository.at_path(Path(tmp) / "relative.db")
        repo.upsert_instruments([
            Instrument("^AEX", "AEX Index", "index"), Instrument("LEADER.AS", "Leader"),
            Instrument("LAGGARD.AS", "Laggard"), Instrument("NEWCOMER.AS", "Newcomer"),
        ])
        symbols = {"AEX": "^AEX", "LEADER": "LEADER.AS", "LAGGARD": "LAGGARD.AS",
                   "NEWCOMER": "NEWCOMER.AS"}
        for name, symbol in symbols.items():
            closes = closes_for(name)
            first = LAST - timedelta(days=len(closes) - 1)
            repo.upsert_prices([
                PriceRow(symbol, first + timedelta(days=i), c, c, c, c, c, 1000)
                for i, c in enumerate(closes)
            ])

        window = MainWindow(lambda: build_watchlist(repo))
        window.resize(1100, 300)
        window.show()
        window.reload()
        print(f"{'Name':<10}{'vs AEX 1M':>12}{'vs AEX 3M':>12}{'vs AEX 1Y':>12}")
        for row in range(window.proxy.rowCount()):
            cells = [window.proxy.index(row, c).data() for c in (0, 8, 9, 10)]
            print(f"{cells[0]:<10}{cells[1]:>12}{cells[2]:>12}{cells[3]:>12}")

        leader = {e.symbol: e for e in build_watchlist(repo)}["LEADER.AS"].relative["1M"]
        by_hand = ((1 + leader.stock_pct / 100) / (1 + leader.ref_pct / 100) - 1) * 100
        print(f"\nLEADER 1M by hand: (1 + {leader.stock_pct:.2f}%) / "
              f"(1 + {leader.ref_pct:.2f}%) - 1 = {by_hand:.2f}%  (table says {leader.pct:.2f}%)")
        row = next(r for r in range(window.proxy.rowCount())
                   if window.proxy.index(r, 0).data() == "Leader")
        print("Tooltip:", window.proxy.index(row, 9).data(3))

        def rows_of(name):
            return repo.get_prices([symbols[name]], LAST - timedelta(days=DAYS), LAST)

        chart = CompareWindow([(symbols[n], n.title(), rows_of(n))
                               for n in ("AEX", "LEADER", "LAGGARD")])
        chart.resize(900, 600)
        chart.show()
        chart.rs_check.setChecked(True)
        chart.select_range("1Y")
        print("\nRelative strength lines, 1Y (start = 100):")
        for symbol, line in chart.relative.items():
            print(f"  {symbol:<11} starts {line[0]:.1f}, ends {line[-1]:.1f}")
        if prefix is not None:
            app.processEvents()
            window.grab().save(f"{prefix}-table.png")
            chart.grab().save(f"{prefix}-chart.png")
            print(f"Pictures saved as {prefix}-table.png and {prefix}-chart.png")
        chart.close()
        window.close()
        repo.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
