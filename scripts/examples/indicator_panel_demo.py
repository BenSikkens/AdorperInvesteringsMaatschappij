"""Look at the grouped list of indicators beside a chart (task 89).

Run from the project root::

    .venv/bin/python scripts/examples/indicator_panel_demo.py [PICTURE_FOLDER]

It works offline on made-up prices, keeps nothing and shows no window. It opens a chart,
prints the list as it reads from top to bottom, changes the RSI period in the window its
settings button opens, and takes the Parabolic SAR out of use. With a folder name it saves
``panel.png`` (the chart with its list).
"""

from __future__ import annotations

import os
import sys
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QCheckBox, QLabel, QToolButton  # noqa: E402

from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402
from aexapp.ui.theme import apply_theme  # noqa: E402


def rows() -> list[PriceRow]:
    """Make 200 days of made-up prices.

    :returns: The rows.
    """
    found = []
    for i in range(200):
        close = 100 + i * 0.2 + (i % 11) - 5
        found.append(PriceRow("DEMO", date(2025, 1, 1) + timedelta(days=i), close - 1, close + 2,
                              close - 2, close, close, 100_000 + i * 500))
    return found


def listed(chart: ChartWindow) -> list[str]:
    """Read the list as the user sees it: headings and the rows that are not hidden.

    :param chart: The chart window.
    :returns: One line per heading or row.
    """
    lines = []
    for heading, (group, column) in chart.controls_panel.groups.items():
        if group.isHidden():
            continue
        lines.append(heading)
        for i in range(1, column.count()):
            row = column.itemAt(i).widget()
            if row.isHidden():
                continue
            box = row if isinstance(row, QCheckBox) else row.findChild(QCheckBox)
            name = box.text() if box else row.findChild(QLabel).text()
            mark = "   " if box is None else "[x]" if box.isChecked() else "[ ]"
            gear = "  (settings)" if row.findChild(QToolButton) else ""
            lines.append(f"  {mark} {name}{gear}")
    return lines


def main(argv: list[str]) -> int:
    """Play the steps above.

    :param argv: Optional folder for the picture.
    :returns: 0.
    """
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    chart = ChartWindow("DEMO", "Demo", rows())
    chart.resize(1100, 800)
    chart.show()
    chart.rsi_check.setChecked(True)
    app.processEvents()
    print("\n".join(listed(chart)))
    chart.rsi_period.setValue(9)        # the field in the window the settings button opens
    print(f"RSI period set to 9: the row says '{chart.rsi_check.text()}'")
    chart.set_unused(frozenset({"sar"}))
    print(f"SAR out of use: its row is gone: {chart.sar_check.parentWidget().isHidden()}")
    if argv:
        app.processEvents()
        chart.grab().save(str(Path(argv[0]) / "panel.png"))
        print(f"Saved panel.png in {argv[0]}")
    chart.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
