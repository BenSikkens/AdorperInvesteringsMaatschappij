"""The indicator guide: a short, plain-language explanation of every chart indicator.

The guide is available in English and in Dutch; a language box at the top switches it at once.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from html import escape

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from aexapp.explanations import (
    DEFAULT_LANGUAGE,
    LANGUAGE_NAMES,
    LANGUAGES,
    normalise_language,
    texts,
)
from aexapp.ui.theme import HEADING_CSS, load_fonts


@dataclass(frozen=True)
class LanguageChoice:
    """Callables that let the guide and the chart tooltips keep the chosen language.

    :param load: Returns the saved language code (``"en"`` or ``"nl"``); anything else counts
        as English.
    :param save: Saves the code; returns ``False`` if it could not be stored.
    """

    load: Callable[[], str]
    save: Callable[[str], bool]


def guide_html(language: str = DEFAULT_LANGUAGE) -> str:
    """Build the text of the guide.

    :param language: ``"en"`` or ``"nl"``; anything else gives English.
    :returns: HTML with a heading per indicator (what it shows, how to read it, what to
        keep in mind), then the meaning of a few words, then a reminder.
    """
    words = texts(language)
    labels = words.labels
    parts = [f"<h2>{escape(labels.heading)}</h2>"]
    for item in words.explanations:
        parts.append(
            f"<h3>{escape(item.name)}</h3>"
            f"<p><b>{escape(labels.shows)}</b> {escape(item.shows)}</p>"
            f"<p><b>{escape(labels.reading)}</b> {escape(item.reading)}</p>"
            f"<p><b>{escape(labels.caution)}</b> {escape(item.caution)}</p>"
        )
    parts.append(f"<h3>{escape(labels.words)}</h3><ul>")
    parts.extend(f"<li><b>{escape(term)}</b>: {escape(meaning)}</li>"
                 for term, meaning in words.glossary)
    parts.append(f"</ul><p><i>{escape(words.reminder)}</i></p>")
    return "".join(parts)


class IndicatorGuide(QDialog):
    """A scrollable window with the guide; it can be read with the keyboard.

    :param parent: Optional Qt parent.
    :param language: The language to open in (``"en"`` or ``"nl"``).
    :param on_language: Called with the code when the reader picks another language, so the
        language can be saved and the tooltips follow; ``None`` changes only the guide.
    """

    def __init__(self, parent: QWidget | None = None, language: str = DEFAULT_LANGUAGE,
                 on_language: Callable[[str], object] | None = None) -> None:
        """Build the language box, the text area and the Close button."""
        super().__init__(parent)
        self._on_language = on_language
        self.language = normalise_language(language)
        self.resize(560, 560)
        self.language_label = QLabel()
        self.language_box = QComboBox()
        for code in LANGUAGES:
            self.language_box.addItem(LANGUAGE_NAMES[code], code)
        self.language_label.setBuddy(self.language_box)
        self.language_box.setCurrentIndex(LANGUAGES.index(self.language))
        self.language_box.currentIndexChanged.connect(self._language_picked)
        top = QHBoxLayout()
        top.addWidget(self.language_label)
        top.addWidget(self.language_box)
        top.addStretch(1)
        self.browser = QTextBrowser()
        self.buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons = self.buttons
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.browser)
        layout.addWidget(buttons)
        self._show_text()

    def _show_text(self) -> None:
        """Fill the window with the text of :attr:`language`."""
        labels = texts(self.language).labels
        self.setWindowTitle(labels.window_title)
        self.language_label.setText(f"{labels.language}:")
        self.language_box.setAccessibleName(labels.language)
        self.buttons.button(QDialogButtonBox.Close).setText(labels.close)
        load_fonts()
        self.browser.document().setDefaultStyleSheet(f"h2, h3 {{{HEADING_CSS}}}")
        self.browser.setHtml(guide_html(self.language))

    def _language_picked(self, _index: int) -> None:
        """Switch the guide to the language chosen in the box and tell the owner."""
        self.language = normalise_language(self.language_box.currentData())
        self._show_text()
        if self._on_language is not None:
            self._on_language(self.language)
