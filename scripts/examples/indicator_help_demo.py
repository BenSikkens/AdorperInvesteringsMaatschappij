"""Demonstrate the plain-language indicator explanations (task 58).

Run from the project root::

    .venv/bin/python scripts/examples/indicator_help_demo.py [PICTURE_FOLDER]

Works offline with made-up prices; it never touches your own data. It prints the
tooltip of every indicator control as a user reads it, shows that a control reached with
the Tab key shows its tip (a mouse click does not add a second one), and opens the
indicator guide. With a folder name it saves ``guide.png`` (the guide window) and
``chart.png`` (the chart with its controls).

Needs a display, or ``QT_QPA_PLATFORM=offscreen``.
"""

import os
import sys
import textwrap
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, Qt  # noqa: E402
from PySide6.QtGui import QFocusEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QToolTip  # noqa: E402

from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402
from aexapp.ui.indicator_guide import IndicatorGuide  # noqa: E402


def made_up_rows(n: int = 120) -> list[PriceRow]:
    """Return ``n`` days of a drifting made-up price."""
    start = date(2026, 1, 1)
    return [
        PriceRow("DEMO.AS", start + timedelta(days=i), 100 + i * 0.2, 102 + i * 0.2,
                 98 + i * 0.2, 100.5 + i * 0.2 + (i % 7), 100.5 + i * 0.2 + (i % 7), 5000)
        for i in range(n)
    ]


def focus(widget, reason, kind=QEvent.FocusIn) -> None:
    """Deliver a focus event with the given reason."""
    QApplication.sendEvent(widget, QFocusEvent(kind, reason))


def main(folder: Path | None) -> int:
    """Print the tooltips, try the keyboard focus and open the guide.

    :param folder: Where to save the two pictures, or ``None``.
    :returns: Process exit code.
    """
    app = QApplication.instance() or QApplication(sys.argv[:1])
    window = ChartWindow("DEMO.AS", "Demo", made_up_rows())
    window.resize(1000, 700)
    window.show()
    window.set_advanced_open(True)
    app.processEvents()

    print("1. The tooltip of each control (what hovering shows):")
    controls = [
        ("SMA", window.sma_check), ("EMA", window.ema_check),
        ("Moving averages...", window.overlay_button),
        ("Bollinger", window.band_check), ("Bands...", window.band_button),
        ("RSI", window.rsi_check), ("RSI period", window.rsi_period),
        ("MACD", window.macd_check), ("MACD...", window.macd_button),
        ("Advanced", window.advanced_button), ("Indicator guide...", window.guide_button),
    ]
    for label, widget in controls:
        print(f"   {label}:")
        print(textwrap.indent(textwrap.fill(widget.toolTip(), 88), "     "))
    missing = [label for label, widget in controls if not widget.toolTip().strip()]

    QToolTip.hideText()
    focus(window.rsi_check, Qt.TabFocusReason)
    shown_on_tab = QToolTip.isVisible() and QToolTip.text() == window.rsi_check.toolTip()
    focus(window.rsi_check, Qt.TabFocusReason, QEvent.FocusOut)
    QToolTip.hideText()
    focus(window.rsi_check, Qt.MouseFocusReason)
    shown_on_click = QToolTip.isVisible()
    QToolTip.hideText()
    print("\n2. Keyboard: Tab onto 'RSI 14' shows its tip:", shown_on_tab)
    print("   A mouse click on it shows a second tip:", shown_on_click)
    print("   Screen readers get the same text as the accessible description:",
          window.rsi_check.accessibleDescription() == window.rsi_check.toolTip())

    guide = IndicatorGuide()
    guide.show()
    app.processEvents()
    text = guide.browser.toPlainText()
    print(f"\n3. Indicator guide: {len(text.split())} words, "
          f"{text.count('What it shows.')} indicators explained, first lines:")
    print(textwrap.indent("\n".join(text.splitlines()[:6]), "     "))
    if folder is not None:
        window.grab().save(str(folder / "chart.png"))
        guide.grab().save(str(folder / "guide.png"))
        print(f"\nPictures saved in {folder}")
    guide.close()
    window.close()
    ok = not missing and shown_on_tab and not shown_on_click
    print("\nResult:", "ok" if ok else f"PROBLEM (missing: {missing})")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
