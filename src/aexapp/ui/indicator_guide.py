"""The indicator guide: a short, plain-language explanation of every chart indicator."""

from __future__ import annotations

from html import escape

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QTextBrowser, QVBoxLayout, QWidget

from aexapp.explanations import EXPLANATIONS, GLOSSARY, REMINDER


def guide_html() -> str:
    """Build the text of the guide.

    :returns: HTML with a heading per indicator (what it shows, how to read it, what to
        keep in mind), then the meaning of a few words, then a reminder.
    """
    parts = ["<h2>Indicators in plain words</h2>"]
    for item in EXPLANATIONS:
        parts.append(
            f"<h3>{escape(item.name)}</h3>"
            f"<p><b>What it shows.</b> {escape(item.shows)}</p>"
            f"<p><b>How to read it.</b> {escape(item.reading)}</p>"
            f"<p><b>Keep in mind.</b> {escape(item.caution)}</p>"
        )
    parts.append("<h3>Words used above</h3><ul>")
    parts.extend(f"<li><b>{escape(term)}</b>: {escape(meaning)}</li>" for term, meaning in GLOSSARY)
    parts.append(f"</ul><p><i>{escape(REMINDER)}</i></p>")
    return "".join(parts)


class IndicatorGuide(QDialog):
    """A scrollable window with the guide; it can be read with the keyboard.

    :param parent: Optional Qt parent.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        """Build the text area and the Close button."""
        super().__init__(parent)
        self.setWindowTitle("Indicator guide")
        self.resize(560, 560)
        self.browser = QTextBrowser()
        self.browser.setHtml(guide_html())
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(self.browser)
        layout.addWidget(buttons)
