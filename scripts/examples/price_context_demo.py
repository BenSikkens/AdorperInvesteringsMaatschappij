"""Demonstrate the 52-week high, low and drawdown columns (task 49).

Run from the project root::

    .venv/bin/python scripts/examples/price_context_demo.py [PICTURE.png]

Works offline with made-up prices in a temporary database; it never touches your
own data. Five made-up stocks show the cases: one that closed at a new high, one
well below its yearly high, one with a high that is more than a year old (it no
longer counts), a newly listed one with only a few days, and one with a single day
(no range). It prints the table, checks the formula by hand for one row, then
stores a new day and shows the values change. With a file name it saves a picture
of the window. Runs without a display by using Qt's offscreen platform.
"""

import os
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.repository import Instrument, PriceRepository, PriceRow  # noqa: E402
from aexapp.ui.main_window import MainWindow  # noqa: E402
from aexapp.watchlist import build_watchlist  # noqa: E402

LAST = date(2026, 12, 24)


def closes_for(name: str) -> list[float]:
    """Return made-up daily closes (oldest first, one per day) for a stock."""
    wave = [100 + 10 * ((i % 40) / 40) for i in range(300)]  # a gentle repeating wave
    if name == "RISER":      # climbs all year and closes at its high
        return [100 + i * 0.5 for i in range(300)]
    if name == "FALLEN":     # peaked 120 days ago, now well below
        return [100 + min(i, 180) * 0.6 - max(0, i - 180) * 0.9 for i in range(300)]
    if name == "OLDPEAK":    # a 300 peak that is now more than a year old
        return [300.0] + [c for c in wave[1:]]
    if name == "NEWLIST":    # listed 8 days ago
        return [50.0, 51.0, 50.5, 52.0, 53.5, 52.5, 51.5, 52.0]
    return [10.0]            # SINGLE: one day only


def main(picture: Path | None) -> int:
    """Build the made-up database, show the table, and check one row by hand.

    :param picture: Where to save a picture of the window, or ``None``.
    :returns: Process exit code.
    """
    app = QApplication.instance() or QApplication(sys.argv[:1])
    names = ["RISER", "FALLEN", "OLDPEAK", "NEWLIST", "SINGLE"]
    with tempfile.TemporaryDirectory() as tmp:
        repo = PriceRepository.at_path(Path(tmp) / "context.db")
        repo.upsert_instruments([Instrument(f"{n}.AS", n.title()) for n in names])
        for name in names:
            closes = closes_for(name)
            first = LAST - timedelta(days=len(closes) - 1)
            repo.upsert_prices([
                PriceRow(f"{name}.AS", first + timedelta(days=i), c, c, c, c, c, 1000)
                for i, c in enumerate(closes)
            ])

        window = MainWindow(lambda: build_watchlist(repo))
        window.resize(900, 360)
        window.show()
        window.reload()
        print(f"{'Name':<10}{'Last close':>12}{'52w high':>11}{'52w low':>10}{'Drawdown':>11}")
        for row in range(window.proxy.rowCount()):
            cells = [window.proxy.index(row, c).data() for c in (0, 2, 5, 6, 7)]
            print(f"{cells[0]:<10}{cells[1]:>12}{cells[2]:>11}{cells[3]:>10}{cells[4]:>11}")

        fallen = {e.symbol: e for e in build_watchlist(repo)}["FALLEN.AS"]
        by_hand = (fallen.high_52w - fallen.last_close) / fallen.high_52w * 100
        print(f"\nFALLEN by hand: ({fallen.high_52w:.2f} - {fallen.last_close:.2f}) / "
              f"{fallen.high_52w:.2f} * 100 = {by_hand:.2f}%  (table says "
              f"{fallen.drawdown_pct:.2f}%)")
        oldpeak = {e.symbol: e for e in build_watchlist(repo)}["OLDPEAK.AS"]
        print(f"OLDPEAK: the 300 peak is older than 252 trading days, so the high is "
              f"{oldpeak.high_52w:.2f}")

        repo.upsert_prices([PriceRow("FALLEN.AS", LAST + timedelta(days=1), 170, 170, 170,
                                     170, 170, 1000)])
        window.reload()
        row = next(r for r in range(window.proxy.rowCount())
                   if window.proxy.index(r, 1).data() == "FALLEN.AS")
        print(f"After a new day at 170 for FALLEN: last close "
              f"{window.proxy.index(row, 2).data()}, drawdown {window.proxy.index(row, 7).data()}")
        if picture is not None:
            app.processEvents()
            window.grab().save(str(picture))
            print(f"Picture saved to {picture}")
        window.close()
        repo.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
