"""Demonstrate Golden Cross and Death Cross signals (task 50).

Run from the project root::

    .venv/bin/python scripts/examples/crossover_demo.py [PICTURE_PREFIX]

Works offline with made-up prices in a temporary database; it never touches your own
data. One price curve falls for 260 days, rises for 120 and falls again, so the 50-day
average crosses the 200-day average upward (Golden Cross) and later downward (Death
Cross). Four stocks are cut off at different days of that curve: one just after the Golden
Cross, one just after the Death Cross, one long after, and one with too little history. The
script prints the days of both crossings, the watchlist column "Signal" with its tooltip,
and what the chart hover line says on the crossing days. With a prefix it saves
``<prefix>-table.png`` and ``<prefix>-chart.png``. Runs without a display by using Qt's
offscreen platform.
"""

import os
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.crossover import find_crossovers  # noqa: E402
from aexapp.repository import Instrument, PriceRepository, PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402
from aexapp.ui.main_window import MainWindow  # noqa: E402
from aexapp.watchlist import build_watchlist  # noqa: E402

LAST = date(2026, 12, 24)


def curve() -> list[float]:
    """Return closes that fall for 260 days, rise for 120 and fall again for 120."""
    down = [200 - i * 100 / 260 for i in range(260)]
    up = [down[-1] + i * 1.2 for i in range(1, 121)]
    return down + up + [up[-1] - i * 1.5 for i in range(1, 121)]


def rows_of(symbol: str, closes: list[float]) -> list[PriceRow]:
    """Return rows for ``closes``, the last one on :data:`LAST`."""
    first = LAST - timedelta(days=len(closes) - 1)
    return [PriceRow(symbol, first + timedelta(days=i), c, c + 1, c - 1, c, c, 1000)
            for i, c in enumerate(closes)]


def main(prefix: Path | None) -> int:
    """Build the made-up database and show the signals in the table and on the chart.

    :param prefix: Start of the picture file names, or ``None`` for no pictures.
    :returns: Process exit code.
    """
    app = QApplication.instance() or QApplication(sys.argv[:1])
    full = curve()
    days = [LAST - timedelta(days=len(full) - 1 - i) for i in range(len(full))]
    golden, death = find_crossovers(days, full)
    print(f"Golden Cross on {golden.day} (day {golden.index}), "
          f"Death Cross on {death.day} (day {death.index})")
    cuts = {"JUSTGOLD": golden.index + 4, "JUSTDEATH": death.index + 2,
            "LONGAGO": death.index + 60, "SHORT": 120}
    with tempfile.TemporaryDirectory() as tmp:
        repo = PriceRepository.at_path(Path(tmp) / "cross.db")
        repo.upsert_instruments([Instrument(f"{n}.AS", n.title()) for n in cuts])
        for name, cut in cuts.items():
            # Each stock ends on the same day, so shift its dates to end on LAST.
            repo.upsert_prices(rows_of(f"{name}.AS", full[:cut]))

        window = MainWindow(lambda: build_watchlist(repo))
        window.resize(1300, 280)
        window.show()
        window.reload()
        print(f"\n{'Name':<11}{'Signal':<18}Tooltip")
        for row in range(window.proxy.rowCount()):
            name = window.proxy.index(row, 0).data()
            signal = window.proxy.index(row, 11).data()
            tip = window.proxy.index(row, 11).data(3) or ""
            print(f"{name:<11}{signal:<18}{tip[:70]}")

        chart = ChartWindow("FULL.AS", "Full history", rows_of("FULL.AS", full))
        chart.resize(1100, 600)
        chart.show()
        chart.cross_check.setChecked(True)
        chart.select_range("Max")
        print("\nChart hover on the crossing days (Golden/Death Cross checkbox on):")
        for item in (golden, death):
            chart.show_bar(item.index)
            text = chart.readout.text()
            print(f"  {text[:10]} ... {text[text.index('(1.0x avg)') + 10:].strip()}")
        chart.show_bar(golden.index - 1)
        print(f"  day before the Golden Cross: ends with '{chart.readout.text()[-10:].strip()}'")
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
