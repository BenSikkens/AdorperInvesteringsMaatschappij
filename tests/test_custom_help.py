"""Tests for the language reference and the Help button of the editor."""

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.script_parser import FUNCTIONS  # noqa: E402
from aexapp.ui.custom_editor import CustomEditor  # noqa: E402
from aexapp.ui.custom_help import reference_text  # noqa: E402
from aexapp.ui.custom_store import CustomStore, SharedCustom  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def qapp():
    """Provide the one Qt application."""
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize("language", ["en", "nl"])
def test_the_app_shows_the_reference_of_the_docs(language):
    """The copy in the package is the page in the docs."""
    page = ROOT / "docs" / language / "indicator-reference.md"
    assert reference_text(language) == page.read_text(encoding="utf-8")


@pytest.mark.parametrize("name", ["indicator-reference.md", "indicator-language.md"])
def test_every_function_is_documented(name):
    """A new function needs a row in the tables."""
    for language in ("en", "nl"):
        text = (ROOT / "docs" / language / name).read_text(encoding="utf-8")
        assert [f for f in FUNCTIONS if f"`{f}(" not in text] == []


def test_help_opens_the_reference_in_the_chosen_language(qapp):
    """The button opens it, and the box switches the language."""
    editor = CustomEditor(SharedCustom(CustomStore(lambda: [], lambda i: True)), language="nl")
    editor.help_button.click()
    window = editor.help_window
    assert window.isVisible() and "Je eerste indicator" in window.browser.toPlainText()
    window.language_box.setCurrentIndex(0)
    assert "Your first indicator" in window.browser.toPlainText()
    editor.help_button.click()
    assert editor.help_window is window
    window.close()
