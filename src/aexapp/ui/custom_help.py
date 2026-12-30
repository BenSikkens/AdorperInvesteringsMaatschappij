"""The language reference, shown from the editor of your own indicators.

The text is a copy of ``docs/en`` and ``docs/nl`` ``indicator-reference.md`` in the
package data, so that the installed app has it too; a test keeps the two the same.
"""

from __future__ import annotations

from importlib import resources

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from aexapp.explanations import LANGUAGE_NAMES, LANGUAGES, normalise_language

NOT_FOUND = "The language reference is missing from this installation."


def reference_text(language: str) -> str:
    """Read the reference.

    :param language: ``"en"`` or ``"nl"``; anything else gives English.
    :returns: Markdown, or a sentence saying it is missing.
    """
    name = f"indicator-reference.{normalise_language(language)}.md"
    try:
        return resources.files("aexapp.data").joinpath(name).read_text("utf-8")
    except OSError:
        return NOT_FOUND


class CustomHelp(QDialog):
    """A scrollable window with the reference and a language box.

    :param language: The language to open in.
    :param parent: Optional Qt parent.
    """

    def __init__(self, language: str, parent: QWidget | None = None) -> None:
        """Build the language box, the text and the Close button."""
        super().__init__(parent)
        self.setWindowTitle("Indicator language")
        self.resize(720, 620)
        self.language_box = QComboBox()
        self.language_box.setAccessibleName("Language")
        for code in LANGUAGES:
            self.language_box.addItem(LANGUAGE_NAMES[code], code)
        self.language_box.setCurrentIndex(LANGUAGES.index(normalise_language(language)))
        self.language_box.currentIndexChanged.connect(lambda _=0: self._show_text())
        top = QHBoxLayout()
        top.addWidget(self.language_box)
        top.addStretch(1)
        self.browser = QTextBrowser()
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.browser)
        layout.addWidget(buttons)
        self._show_text()

    def _show_text(self) -> None:
        """Fill the window with the reference of the chosen language."""
        self.browser.setMarkdown(reference_text(self.language_box.currentData()))
