"""Tests for the Dutch indicator guide and tooltips (task 70, offscreen Qt)."""

import json
import os
import re
from datetime import date, timedelta
from html import escape

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.explanations import (  # noqa: E402
    DEFAULT_LANGUAGE,
    EXPLANATIONS,
    GLOSSARY,
    LANGUAGE_NAMES,
    LANGUAGES,
    explanation,
    normalise_language,
    texts,
)
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.settings import Settings  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402
from aexapp.ui.indicator_guide import IndicatorGuide, LanguageChoice, guide_html  # noqa: E402
from aexapp.ui.main_window import MainWindow  # noqa: E402
from aexapp.watchlist import WatchlistEntry  # noqa: E402

#: Dutch words that need the list of words when a text uses them.
DUTCH_JARGON = ("overgekocht", "oververkocht", "trend", "slotkoers", "handelsdag")


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def make_rows(n=60):
    """Build ``n`` daily rows of rising made-up prices.

    :param n: Number of days.
    :returns: The rows, oldest first.
    """
    start = date(2026, 1, 1)
    return [PriceRow("A.AS", start + timedelta(days=i), 10 + i * 0.1, 11 + i * 0.1,
                     9 + i * 0.1, 10.5 + i * 0.1, 10.5 + i * 0.1, 1000) for i in range(n)]


def sentences(text):
    """Split a text into sentences.

    :param text: The text.
    :returns: Its sentences.
    """
    return [part for part in re.split(r"(?<=[.!?])\s+", text.strip()) if part]


class MemoryLanguage:
    """A language store that keeps the code in memory."""

    def __init__(self, code="en", fail_save=False):
        """Start with ``code`` saved.

        :param code: The stored language code.
        :param fail_save: Make saving raise, as a broken settings store would.
        """
        self.code = code
        self.fail_save = fail_save
        self.saves = []

    def choice(self):
        """Return the :class:`LanguageChoice` that reads and writes this store."""
        return LanguageChoice(load=lambda: self.code, save=self.save)

    def save(self, code):
        """Keep the code.

        :param code: The language code.
        :returns: ``True``.
        """
        if self.fail_save:
            raise OSError("disk full")
        self.code = code
        self.saves.append(code)
        return True


# -- both languages say the same things ------------------------------------------------------


def test_both_languages_explain_the_same_indicators_in_the_same_order():
    """A new indicator cannot be added in one language only."""
    english, dutch = texts("en"), texts("nl")
    assert [e.key for e in english.explanations] == [e.key for e in dutch.explanations]
    assert [e.key for e in english.explanations] == [e.key for e in EXPLANATIONS]
    assert len(english.glossary) == len(dutch.glossary) == len(GLOSSARY)
    assert english.control_tips.keys() == dutch.control_tips.keys()
    assert english.labels.__dict__.keys() == dutch.labels.__dict__.keys()


def test_every_dutch_text_is_filled_in_and_differs_from_the_english():
    """No field is empty and none was left in English by mistake."""
    for dutch in texts("nl").explanations:
        english = explanation(dutch.key, "en")
        for field in ("name", "tip", "shows", "reading", "caution"):
            text = getattr(dutch, field)
            assert text.strip()
            if field != "name":
                assert text != getattr(english, field)
    for (term, meaning), (_, en_meaning) in zip(texts("nl").glossary, GLOSSARY, strict=True):
        assert term.strip() and meaning.strip() and meaning != en_meaning
    assert texts("nl").reminder != texts("en").reminder
    assert all(getattr(texts("nl").labels, f) for f in texts("nl").labels.__dict__)
    assert all(texts("nl").control_tips.values())


def test_dutch_tips_are_as_short_as_the_english_ones():
    """A tooltip is one to four sentences, and not much longer than the English one."""
    for dutch in texts("nl").explanations:
        english = explanation(dutch.key, "en")
        assert 1 <= len(sentences(dutch.tip)) <= 4
        assert len(dutch.tip) <= 1.5 * len(english.tip)
    for name, text in texts("nl").control_tips.items():
        assert 1 <= len(sentences(text)) <= 4
        assert len(text) <= 1.5 * len(texts("en").control_tips[name])


def test_dutch_jargon_is_in_the_list_of_words():
    """A hard word used in the Dutch texts is explained in the Dutch list of words."""
    dutch = texts("nl")
    defined = {term.lower() for term, _ in dutch.glossary}
    body = " ".join(" ".join((e.tip, e.shows, e.reading, e.caution))
                    for e in dutch.explanations).lower()
    for word in DUTCH_JARGON:
        if word in body:
            assert word in defined, word
    for word in ("overgekocht", "oververkocht"):
        assert word in defined


# -- choosing the language -------------------------------------------------------------------


@pytest.mark.parametrize("value, expected", [
    ("en", "en"), ("nl", "nl"), ("NL", "nl"), (" nl ", "nl"), ("de", "en"), ("", "en"),
    (None, "en"), (5, "en"), (["nl"], "en"),
])
def test_an_unknown_language_falls_back_to_english(value, expected):
    """Only the known codes are used; anything else is English, never an error."""
    assert normalise_language(value) == expected
    assert texts(value).labels.window_title == texts(expected).labels.window_title


def test_the_language_names_cover_every_language():
    """The language box can name each language, in that language."""
    assert set(LANGUAGE_NAMES) == set(LANGUAGES)
    assert LANGUAGE_NAMES["nl"] == "Nederlands" and DEFAULT_LANGUAGE == "en"


def test_settings_keep_the_language_and_fall_back_to_english(tmp_path):
    """Default English, remembered when set, English for a missing or odd value."""
    path = tmp_path / "settings.json"
    settings = Settings(path)
    assert settings.language == "en"
    assert settings.set_language("nl")
    assert Settings(path).language == "nl"
    assert settings.set_language("klingon") and Settings(path).language == "en"
    for odd in ("klingon", 7, None, ["nl"], {"a": 1}):
        path.write_text(json.dumps({"language": odd}))
        assert Settings(path).language == "en"
    path.write_text("{}")
    assert Settings(path).language == "en"


# -- the guide ---------------------------------------------------------------------------------


def test_the_dutch_guide_has_the_same_sections_as_the_english():
    """Every indicator, the list of words and the reminder, with Dutch headings."""
    english, dutch = guide_html("en"), guide_html("nl")
    assert english == guide_html()
    assert english.count("<h3>") == dutch.count("<h3>") == len(EXPLANATIONS) + 1
    assert dutch.count("<li>") == len(GLOSSARY)
    assert "Indicatoren in gewone woorden" in dutch and "Woorden die hierboven staan" in dutch
    assert texts("nl").reminder in dutch
    for item in texts("nl").explanations:
        for text in (item.name, item.reading, item.caution):
            assert escape(text) in dutch
    assert "Indicators in plain words" not in dutch


def test_the_guide_opens_in_the_given_language_and_switches_at_once(qapp):
    """Picking Nederlands in the language box changes the text and the title now."""
    heard = []
    guide = IndicatorGuide(language="en", on_language=heard.append)
    assert guide.windowTitle() == "Indicator guide"
    assert "Indicators in plain words" in guide.browser.toPlainText()
    guide.language_box.setCurrentIndex(LANGUAGES.index("nl"))
    assert guide.language == "nl" and heard == ["nl"]
    assert guide.windowTitle() == "Indicatorgids"
    assert "Indicatoren in gewone woorden" in guide.browser.toPlainText()
    assert guide.language_label.text() == "Taal:"
    assert guide.buttons.button(guide.buttons.StandardButton.Close).text() == "Sluiten"
    guide.language_box.setCurrentIndex(0)
    assert guide.windowTitle() == "Indicator guide" and heard == ["nl", "en"]
    guide.close()


def test_the_guide_opens_in_dutch_and_ignores_a_bad_code(qapp):
    """A saved Dutch choice opens the Dutch guide; a bad code opens the English one."""
    dutch = IndicatorGuide(language="nl")
    assert dutch.windowTitle() == "Indicatorgids"
    assert dutch.language_box.currentData() == "nl"
    odd = IndicatorGuide(language="xx")
    assert odd.windowTitle() == "Indicator guide"
    dutch.close()
    odd.close()


def test_the_guide_can_be_used_with_the_keyboard(qapp):
    """The language box takes the focus, and Escape closes the guide."""
    guide = IndicatorGuide()
    guide.show()
    guide.activateWindow()
    QTest.qWaitForWindowActive(guide)
    assert guide.language_box.focusPolicy() != Qt.NoFocus
    assert guide.language_box.accessibleName() == "Language"
    guide.language_box.setFocus()
    QTest.keyClick(guide.language_box, Qt.Key_Down)
    assert guide.language == "nl"
    QTest.keyClick(guide, Qt.Key_Escape)
    assert not guide.isVisible()


# -- the tooltips ----------------------------------------------------------------------------


def tip_controls(window):
    """Map each explained control of a chart to the key of its explanation.

    :param window: A chart window.
    :returns: ``{control: key}``.
    """
    return {window.sma_check: "sma", window.ema_check: "ema", window.band_check: "bollinger",
            window.volume_period: "volume", window.cross_check: "crossover",
            window.gap_check: "gaps", window.pattern_check: "patterns",
            window.div_check: "divergence", window.sar_check: "sar",
            window.rsi_check: "rsi",
            window.macd_check: "macd", window.atr_check: "atr",
            window.adx_check: "adx",
            window.stoch_check: "stochastic", window.obv_check: "obv",
            window.support_check: "support", window.pivot_check: "pivots",
            window.fib_check: "fibonacci"}


def test_a_chart_without_a_choice_uses_english(qapp):
    """No language store: English tooltips, as before."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    assert window.language == "en"
    for control, key in tip_controls(window).items():
        assert control.toolTip() == explanation(key, "en").tip
    window.close()


def test_the_tooltips_follow_the_saved_language(qapp):
    """A Dutch choice gives Dutch tooltips and accessible descriptions on every control."""
    store = MemoryLanguage("nl")
    window = ChartWindow("A.AS", "Alpha", make_rows(), language_choice=store.choice())
    assert window.language == "nl"
    for control, key in tip_controls(window).items():
        assert control.toolTip() == explanation(key, "nl").tip
        assert control.accessibleDescription() == explanation(key, "nl").tip
    tips = texts("nl").control_tips
    for name, text in tips.items():
        assert getattr(window, name).toolTip() == text
    window.close()


def test_changing_the_language_updates_the_tooltips_and_saves(qapp):
    """set_language swaps every tooltip at once and remembers the choice."""
    store = MemoryLanguage("en")
    window = ChartWindow("A.AS", "Alpha", make_rows(), language_choice=store.choice())
    window.set_language("nl")
    assert store.saves == ["nl"]
    assert window.rsi_check.toolTip() == explanation("rsi", "nl").tip
    assert window.guide_button.toolTip() == texts("nl").control_tips["guide_button"]
    window.set_language("en")
    assert window.rsi_check.toolTip() == explanation("rsi", "en").tip
    assert store.saves == ["nl", "en"]
    window.close()


def test_a_broken_language_store_never_stops_the_chart(qapp):
    """A store that raises on load gives English; one that raises on save is survived."""
    def boom():
        raise OSError("gone")
    window = ChartWindow("A.AS", "Alpha", make_rows(),
                         language_choice=LanguageChoice(load=boom, save=lambda c: False))
    assert window.language == "en"
    window.close()
    store = MemoryLanguage("en", fail_save=True)
    window = ChartWindow("A.AS", "Alpha", make_rows(), language_choice=store.choice())
    window.set_language("nl")
    assert window.language == "nl" and window.sma_check.toolTip() == explanation("sma", "nl").tip
    window.close()
    odd = ChartWindow("A.AS", "Alpha", make_rows(), language_choice=MemoryLanguage("zz").choice())
    assert odd.language == "en"
    odd.close()


def test_the_guide_button_opens_the_guide_in_the_charts_language(qapp, monkeypatch):
    """The guide starts in the chart's language; switching it changes the chart's tooltips."""
    store = MemoryLanguage("nl")
    window = ChartWindow("A.AS", "Alpha", make_rows(), language_choice=store.choice())
    opened = []
    monkeypatch.setattr(IndicatorGuide, "exec", lambda self: opened.append(self) or 0)
    window.guide_button.click()
    guide = opened[0]
    assert guide.language == "nl" and guide.windowTitle() == "Indicatorgids"
    guide.language_box.setCurrentIndex(LANGUAGES.index("en"))
    assert window.language == "en" and store.code == "en"
    assert window.macd_check.toolTip() == explanation("macd", "en").tip
    guide.close()
    window.close()


def test_the_main_window_gives_its_charts_the_language_choice(qapp):
    """A chart opened from the watchlist uses the saved language."""
    store = MemoryLanguage("nl")
    window = MainWindow(
        lambda: [WatchlistEntry("A.AS", "Alpha", 5.0, 1.0, date(2026, 12, 21))],
        load_prices=lambda symbol: make_rows(), language_choice=store.choice())
    window.reload()
    window.table.opened.emit(window.table.shown_entries()[0])
    chart = window.charts[-1]
    assert chart.language == "nl"
    assert chart.sma_check.toolTip() == explanation("sma", "nl").tip
    chart.close()
    QApplication.processEvents()
    window.close()
