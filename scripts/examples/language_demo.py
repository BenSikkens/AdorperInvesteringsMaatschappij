"""Demonstrate the Dutch indicator guide and tooltips (task 70).

Run from the project root::

    .venv/bin/python scripts/examples/language_demo.py [PICTURE_FOLDER]

Works offline with made-up prices and a temporary settings file; it never touches your own
data. It:

1. checks that English and Dutch explain the same indicators and the same words,
2. opens a chart with no language saved (English) and prints two tooltips,
3. opens the indicator guide, picks Nederlands in its language box, and prints the new
   title, the first heading and the tooltips of the same chart,
4. shows the choice in the settings file and opens a new chart: Dutch from the start,
5. puts an unknown language in the settings file: English again, no error.

Needs a display, or ``QT_QPA_PLATFORM=offscreen``. With a folder name it saves ``guide-en.png``
and ``guide-nl.png``.
"""

import json
import os
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.explanations import LANGUAGES, texts  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.settings import Settings  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402
from aexapp.ui.indicator_guide import IndicatorGuide, LanguageChoice  # noqa: E402


def make_rows(count: int = 120) -> list[PriceRow]:
    """Build made-up daily prices.

    :param count: Number of days.
    :returns: The rows, oldest first.
    """
    start = date(2026, 1, 1)
    return [PriceRow("A.AS", start + timedelta(days=i), 10 + i / 10, 11 + i / 10, 9 + i / 10,
                     10 + i / 10, 10 + i / 10, 1000) for i in range(count)]


def open_chart(path: Path) -> ChartWindow:
    """Open a chart whose language is kept in a settings file.

    :param path: The settings file.
    :returns: The chart window.
    """
    settings = Settings(path)
    return ChartWindow("A.AS", "Alpha", make_rows(), language_choice=LanguageChoice(
        load=lambda: settings.language, save=settings.set_language))


def first_words(text: str, count: int = 9) -> str:
    """Return the first words of a text, for a short printout.

    :param text: The text.
    :param count: How many words.
    :returns: The words followed by an ellipsis.
    """
    return " ".join(text.split()[:count]) + " ..."


def main(folder: Path | None) -> int:
    """Play the steps above.

    :param folder: Where to save the pictures, or ``None``.
    :returns: Process exit code.
    """
    app = QApplication.instance() or QApplication(sys.argv[:1])
    english, dutch = texts("en"), texts("nl")
    same = ([e.key for e in english.explanations] == [e.key for e in dutch.explanations]
            and len(english.glossary) == len(dutch.glossary))
    print(f"1. Languages: {', '.join(LANGUAGES)}. The same {len(english.explanations)} "
          f"indicators and {len(english.glossary)} words in both: {same}")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "settings.json"
        chart = open_chart(path)
        print(f"2. No language saved, so '{chart.language}'. Tooltips:")
        print(f"   RSI: {first_words(chart.rsi_check.toolTip())}")
        print(f"   Indicator guide button: {first_words(chart.guide_button.toolTip())}")

        guide = IndicatorGuide(chart, chart.language, chart.set_language)
        if folder is not None:
            guide.grab().save(str(folder / "guide-en.png"))
        guide.language_box.setCurrentIndex(LANGUAGES.index("nl"))
        app.processEvents()
        heading = guide.browser.toPlainText().splitlines()[0]
        print(f"3. Nederlands picked in the guide: title '{guide.windowTitle()}', "
              f"heading '{heading}'")
        print(f"   RSI: {first_words(chart.rsi_check.toolTip())}")
        print(f"   Indicator guide button: {first_words(chart.guide_button.toolTip())}")
        if folder is not None:
            guide.grab().save(str(folder / "guide-nl.png"))
        guide.close()
        chart.close()

        print(f"4. Settings file: {json.loads(path.read_text())}")
        again = open_chart(path)
        print(f"   New chart: language '{again.language}', SMA tooltip: "
              f"{first_words(again.sma_check.toolTip())}")
        again.close()

        path.write_text(json.dumps({"language": "klingon"}))
        odd = open_chart(path)
        print(f"5. Unknown language 'klingon' in the file: chart uses '{odd.language}'")
        odd.close()
    app.processEvents()
    return 0


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    raise SystemExit(main(out))
