"""Tests for the plain-language indicator explanations: tooltips, keyboard focus, the guide."""

import os
import re
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, Qt  # noqa: E402
from PySide6.QtGui import QFocusEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QToolTip  # noqa: E402

from aexapp.explanations import EXPLANATIONS, GLOSSARY, REMINDER, explanation  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402
from aexapp.ui.indicator_guide import IndicatorGuide, guide_html  # noqa: E402

#: Trade words that must not appear in an explanation unless they are defined in the glossary.
JARGON = ("standard deviation", "exponential", "oscillator", "volatility", "momentum",
          "convergence", "divergence", "histogram", "crossover", "whipsaw")


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def make_rows(n=60):
    """Build ``n`` daily rows."""
    start = date(2026, 1, 1)
    return [
        PriceRow("A.AS", start + timedelta(days=i), 10 + i * 0.1, 11 + i * 0.1, 9 + i * 0.1,
                 10.5 + i * 0.1, 10.5 + i * 0.1, 1000)
        for i in range(n)
    ]


def sentences(text):
    """Split a text into sentences."""
    return [part for part in re.split(r"(?<=[.!?])\s+", text.strip()) if part]


def test_every_indicator_is_explained_in_all_four_ways():
    """Each indicator has a name, a tip, what it shows, how to read it and a caution."""
    assert [e.key for e in EXPLANATIONS] == [
        "sma", "ema", "bollinger", "rsi", "macd", "volume", "crossover", "atr",
        "adx", "stochastic", "obv", "gaps", "patterns", "support", "pivots", "fibonacci",
        "divergence", "sar"]
    for item in EXPLANATIONS:
        for text in (item.name, item.tip, item.shows, item.reading, item.caution):
            assert text.strip()
    with pytest.raises(KeyError):
        explanation("nope")


def test_tips_are_short_enough_for_a_tooltip():
    """A tooltip is one to four sentences and fits on a few lines."""
    for item in EXPLANATIONS:
        assert 1 <= len(sentences(item.tip)) <= 4, item.key
        assert len(item.tip) <= 340, item.key


def test_explanations_avoid_jargon():
    """None of the trade words below appears in the texts, unless the glossary defines it."""
    defined = {term.lower() for term, _ in GLOSSARY}
    for item in EXPLANATIONS:
        body = " ".join((item.tip, item.shows, item.reading, item.caution)).lower()
        for word in JARGON:
            assert word in defined or word not in body, f"{item.key} uses '{word}'"


def test_the_few_hard_words_are_defined():
    """Words the texts rely on ("overbought", "trend", ...) are in the glossary."""
    terms = {term.lower() for term, _ in GLOSSARY}
    body = " ".join(
        " ".join((e.tip, e.shows, e.reading, e.caution)) for e in EXPLANATIONS).lower()
    for word in ("overbought", "oversold", "trend", "trading day", "average", "closing price"):
        if word in body:
            assert word in terms, word
    assert all(meaning.strip() for _, meaning in GLOSSARY)


def test_texts_do_not_depend_on_the_chosen_periods():
    """The periods can be changed, so the texts never promise a fixed number of days."""
    body = " ".join(" ".join((e.tip, e.shows, e.reading)) for e in EXPLANATIONS)
    assert not re.search(r"\b(20|50|12|26)[- ]day", body)


def controls(window):
    """Return the indicator checkboxes of a chart with the key of their explanation."""
    return [
        (window.sma_check, "sma"), (window.ema_check, "ema"),
        (window.band_check, "bollinger"), (window.rsi_check, "rsi"),
        (window.macd_check, "macd"), (window.atr_check, "atr"), (window.adx_check, "adx"),
        (window.stoch_check, "stochastic"), (window.obv_check, "obv"),
        (window.gap_check, "gaps"), (window.pattern_check, "patterns"),
        (window.support_check, "support"), (window.pivot_check, "pivots"),
        (window.fib_check, "fibonacci"), (window.sar_check, "sar"),
        (window.div_check, "divergence"),
    ]


def test_each_indicator_checkbox_has_its_explanation_as_tooltip(qapp):
    """Hover text and accessible description are the plain-language tip."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    for widget, key in controls(window):
        assert widget.toolTip() == explanation(key).tip
        assert widget.accessibleDescription() == explanation(key).tip


def test_the_other_controls_explain_themselves_too(qapp):
    """The buttons and the period box that go with the indicators have a tooltip."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    for widget in (window.overlay_button, window.band_button, window.macd_button,
                   window.rsi_period, window.guide_button, window.advanced_button):
        assert widget.toolTip().strip(), widget
    assert "14" in window.rsi_period.toolTip()


def focus(widget, reason, kind=QEvent.FocusIn):
    """Deliver a focus event with the given reason to a widget."""
    QApplication.sendEvent(widget, QFocusEvent(kind, reason))


def test_keyboard_focus_shows_the_tooltip_and_leaving_hides_it(qapp):
    """Tabbing onto a control shows its tip; moving on hides it."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.show()
    for widget, key in controls(window):
        QToolTip.hideText()
        widget.setVisible(True)
        focus(widget, Qt.TabFocusReason)
        assert QToolTip.isVisible(), key
        assert QToolTip.text() == explanation(key).tip
        focus(widget, Qt.TabFocusReason, QEvent.FocusOut)
        assert not QToolTip.isVisible(), key


def test_a_mouse_click_does_not_pop_up_a_second_tooltip(qapp):
    """Focus from the mouse is left alone: hovering already shows the tip."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.show()
    QToolTip.hideText()
    focus(window.sma_check, Qt.MouseFocusReason)
    assert not QToolTip.isVisible()


def test_the_guide_covers_every_indicator_and_the_words(qapp):
    """The guide names each indicator, explains it in three parts, and defines the words."""
    html = guide_html()
    for item in EXPLANATIONS:
        assert item.name in html
        assert item.shows.split(".")[0] in html
    for label in ("What it shows.", "How to read it.", "Keep in mind."):
        assert html.count(label) == len(EXPLANATIONS)
    for term, _ in GLOSSARY:
        assert term in html
    assert REMINDER in html
    dialog = IndicatorGuide()
    assert dialog.browser.toPlainText().startswith("Indicators in plain words")
    assert dialog.browser.focusPolicy() != Qt.NoFocus  # it can be scrolled from the keyboard


def test_the_guide_button_is_always_in_view_and_opens_the_guide(qapp, monkeypatch):
    """It sits in the basic row, folded or not, and opens the guide window."""
    opened = []
    monkeypatch.setattr(IndicatorGuide, "exec", lambda self: opened.append(self) or 0)
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.show()
    assert not window.advanced_open and window.guide_button.isVisible()
    window.guide_button.click()
    assert len(opened) == 1


def test_a_chart_without_data_still_offers_the_guide(qapp):
    """With no stored prices the indicator controls are off but the guide is available."""
    window = ChartWindow("A.AS", "Alpha", [])
    assert window.guide_button.isEnabled()
    assert not window.rsi_check.isEnabled()
