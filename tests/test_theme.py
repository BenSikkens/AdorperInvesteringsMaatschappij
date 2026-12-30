"""Tests for the house colours and headings: one source, readable, the same everywhere."""

import os
import re
from datetime import date
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QColor, QFontInfo, QPalette  # noqa: E402
from PySide6.QtWidgets import QApplication, QCheckBox, QGroupBox, QLabel  # noqa: E402

from aexapp import colours  # noqa: E402
from aexapp.refresh import RefreshResult, Status  # noqa: E402
from aexapp.repository import Instrument, PriceRepository, PriceRow  # noqa: E402
from aexapp.ui.main_window import IndexOverview, MainWindow, WatchlistChoice  # noqa: E402
from aexapp.ui.status_banner import StatusBanner  # noqa: E402
from aexapp.ui.theme import (  # noqa: E402
    HEADING_FAMILY,
    HEADING_FONT,
    apply_theme,
    heading_font,
    letter_group_title,
    load_fonts,
    palette,
)
from aexapp.ui.welcome_dialog import WELCOME_TEXT  # noqa: E402
from aexapp.watchlist import build_watchlist, list_choices  # noqa: E402

SOURCE = Path(__file__).resolve().parent.parent / "src" / "aexapp"


@pytest.fixture(scope="module")
def qapp():
    """Provide the one Qt application."""
    return QApplication.instance() or QApplication([])


@pytest.fixture
def themed(qapp):
    """Apply the house style for one test, and take it off again."""
    style, before, font = qapp.style().name(), qapp.palette(), qapp.font()
    apply_theme(qapp)
    yield qapp
    qapp.setStyle(style)
    qapp.setPalette(before)
    qapp.setFont(font)
    qapp.processEvents()    # restyle what earlier tests left now, not in a later test


@pytest.mark.parametrize(("text", "background"), colours.TEXT_PAIRS)
def test_every_text_is_readable_on_its_background(text, background):
    """At least 4.5 to 1."""
    assert colours.contrast(text, background) >= 4.5


def test_the_contrast_rule_and_why_gold_is_not_for_text():
    """Black on white is 21 to 1; gold on chalk is too faint for small text."""
    assert round(colours.contrast("#000000", "#FFFFFF")) == 21
    assert colours.contrast(colours.OLD_GOLD, colours.CHALK_WHITE) < 4.5
    assert all(text not in (colours.OLD_GOLD, colours.LIGHT_GOLD)
               for text, _ in colours.TEXT_PAIRS)


def test_the_colours_are_written_down_in_one_place():
    """No screen writes a colour itself; the chart lines follow with the charts."""
    charts = {"chart_window.py", "compare_window.py"}
    found = {
        path.name: re.findall(r"#[0-9a-fA-F]{6}\b|Qt\.(?:black|white)\b", path.read_text("utf-8"))
        for path in (SOURCE / "ui").glob("*.py") if path.name not in charts
    }
    assert {name: hits for name, hits in found.items() if hits} == {}


def test_the_app_gets_the_house_colours(themed):
    """Fusion with our palette, so a dark system setting changes nothing."""
    used = themed.palette()
    assert themed.style().name().lower() == "fusion"
    assert used.color(QPalette.Window) == QColor(colours.CHALK_WHITE)
    assert used.color(QPalette.WindowText) == QColor(colours.WIERDE_GREEN)
    assert used.color(QPalette.Highlight) == palette().color(QPalette.Highlight)


def test_the_heading_font_is_shipped_and_used(qapp):
    """Nothing has to be installed, and the licence goes with the font."""
    assert load_fonts() and HEADING_FONT.is_file()
    assert HEADING_FONT.with_name("OFL-Marcellus.txt").is_file()
    assert QFontInfo(heading_font()).family() == HEADING_FAMILY
    assert HEADING_FAMILY in WELCOME_TEXT


def test_a_group_title_is_a_heading_and_its_contents_are_not(qapp):
    """Only the title changes its lettering."""
    group = QGroupBox("Lines")
    box = QCheckBox("SMA", group)
    letter_group_title(group)
    assert group.font().family() == HEADING_FAMILY and box.font().family() != HEADING_FAMILY


def test_banners_say_it_in_words_and_take_the_colours_from_one_place(qapp):
    """Warnings and failures are told apart by their text, coloured from the module."""
    banner = StatusBanner()
    banner.show_warning("Old prices.")
    assert colours.WARNING_BACKGROUND in banner.styleSheet() and banner.text() == "Old prices."
    banner.show_error("The update failed.")
    assert colours.ERROR_BACKGROUND in banner.styleSheet()
    banner.show_result(RefreshResult(Status.UNAVAILABLE, "Data source unavailable."))
    assert colours.ERROR_TEXT in banner.styleSheet()


@pytest.mark.parametrize("points", [1.0, 1.5])
def test_the_start_page_still_fits_in_the_house_style(themed, tmp_path, points):
    """The panel shows its four columns whole at 1300 by 640."""
    larger = themed.font()
    larger.setPointSizeF(larger.pointSizeF() * points)
    themed.setFont(larger)
    names = [f"S{n}.AS" for n in range(6)]
    repo = PriceRepository.at_path(tmp_path / "theme.db")
    try:
        repo.upsert_instruments([Instrument(n, f"Koninklijke {n}", "stock") for n in names])
        repo.upsert_prices(
            [PriceRow(n, date(2026, 12, 28), 1, 2, 0.5, 1.5, 1.5, 10) for n in names])
        window = MainWindow(
            lambda: build_watchlist(repo, names),
            indexes=[IndexOverview("AEX", lambda: build_watchlist(repo))],
            watchlist_choice=WatchlistChoice(
                choices=lambda: list_choices(repo), current=lambda: names,
                save=lambda symbols: True),
            today=lambda: date(2026, 12, 29))
        window.resize(1300, 640)
        window.reload()
        window.show()
        QApplication.processEvents()
        assert window.width() == 1300 and window.height() == 640
        assert window.table.horizontalScrollBar().maximum() == 0
        assert colours.HEADER in window.table.styleSheet()
        heading = window.heading
        assert isinstance(heading, QLabel) and HEADING_FAMILY in heading.styleSheet()
        window.close()
    finally:
        repo.close()
