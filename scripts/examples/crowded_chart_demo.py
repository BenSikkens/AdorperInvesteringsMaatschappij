"""Switch on every indicator panel in a small chart window and scroll through them.

Run from the project root::

    python scripts/examples/crowded_chart_demo.py [folder] [--large-font]

It works offline on made-up prices and shows no window. It prints the height of every chart
on screen at the top and the bottom of the scroll bar, and again in a window tall enough for
everything. With a folder name it saves pictures; ``--large-font`` uses a font 1.5 times as
large, as Windows does.
"""

from __future__ import annotations

import os
import sys
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402

CHECKS = ("rsi_check", "macd_check", "atr_check", "adx_check", "stoch_check", "obv_check")


def rows() -> list[PriceRow]:
    """Make 200 days of wavy made-up prices with volumes in the millions.

    :returns: The rows.
    """
    out = []
    for i in range(200):
        price = 100 + (i % 40 if i % 80 < 40 else 40 - i % 40) + i * 0.1
        out.append(PriceRow("DEMO", date(2026, 1, 1) + timedelta(days=i), price, price + 2,
                            price - 2, price + 1, price + 1, 1_000_000 + i % 30 * 90_000))
    return out


def main(argv: list[str]) -> int:
    """Show the crowded chart and report the heights.

    :param argv: Optional folder for pictures, optionally ``--large-font``.
    :returns: 0.
    """
    app = QApplication.instance() or QApplication([])
    large = "--large-font" in argv
    folders = [a for a in argv if not a.startswith("--")]
    if large:
        font = app.font()
        font.setPointSizeF(font.pointSizeF() * 1.5)
        app.setFont(font)
    chart = ChartWindow("DEMO", "Demo", rows())
    chart.resize(1000, 640)
    chart.show()
    app.processEvents()
    for name in CHECKS:
        getattr(chart, name).setChecked(True)
    app.processEvents()
    named = (("price", chart.price_plot), ("volume", chart.volume_plot),
             ("RSI", chart.rsi_plot), ("MACD", chart.macd_plot), ("ATR", chart.atr_plot),
             ("ADX", chart.adx_plot), ("Stoch", chart.stoch_plot), ("OBV", chart.obv_plot))

    def report(what: str, picture: str) -> None:
        app.processEvents()
        app.processEvents()
        heights = [f"{n} {p.size().height():.0f}" for n, p in named if p.isVisible()]
        share = chart.price_plot.size().height() / chart._chart_height()
        bar = "scroll bar" if chart.panel_scroll.isVisible() else "no scroll bar"
        print(f"{what:12}: {', '.join(heights)} (price {share:.0%}, {bar})")
        if folders:
            chart.grab().save(str(Path(folders[0]) / f"{picture}.png"))

    chart.panel_scroll.setValue(0)
    report("Top", "crowded-top")
    chart.panel_scroll.setValue(chart.panel_scroll.maximum())
    report("Bottom", "crowded-bottom")
    chart.resize(1000, 1600)
    report("Tall window", "crowded-tall")
    chart.close()
    chart.deleteLater()
    app.processEvents()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
