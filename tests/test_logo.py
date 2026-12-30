"""Tests for the logo on the start page and welcome screen, and for the app's icon."""

import os
import struct
from datetime import date
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.branding import APP_NAME  # noqa: E402
from aexapp.repository import Instrument, PriceRepository, PriceRow  # noqa: E402
from aexapp.ui.logo import LOGO_DIR, LOGO_FILE, MARK_SIZES, app_icon, logo_label  # noqa: E402
from aexapp.ui.main_window import IndexOverview, MainWindow, WatchlistChoice  # noqa: E402
from aexapp.ui.welcome_dialog import WelcomeDialog  # noqa: E402
from aexapp.watchlist import build_watchlist, list_choices  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def qapp():
    """Provide the one Qt application."""
    return QApplication.instance() or QApplication([])


def test_the_icon_has_every_size(qapp):
    """Windows and the taskbar get the mark at 32 pixels and the other sizes."""
    assert sorted(s.width() for s in app_icon().availableSizes()) == list(MARK_SIZES)


def test_the_windows_icon_file_holds_the_same_sizes():
    """The program file and the installer use one icon with all sizes."""
    data = (LOGO_DIR / "AI-mij.ico").read_bytes()
    _, kind, count = struct.unpack("<HHH", data[:6])
    assert kind == 1 and count == len(MARK_SIZES)
    for n, size in enumerate(MARK_SIZES):
        width, _, _, _, _, _, length, offset = struct.unpack(
            "<BBBBHHII", data[6 + 16 * n:22 + 16 * n])
        assert (width or 256) == size
        assert data[offset:offset + 4] == b"\x89PNG" and offset + length <= len(data)


def test_the_logo_is_read_as_the_company_name(qapp):
    """It is a picture with the name for a screen reader."""
    label = logo_label(150)
    assert label.accessibleName() == APP_NAME
    assert label.pixmap().height() == round(150 * label.devicePixelRatioF())


def test_a_missing_image_shows_the_name_instead(qapp, tmp_path):
    """The app still opens when the picture cannot be read."""
    label = logo_label(150, tmp_path / "gone.png")
    assert label.text() == APP_NAME
    assert LOGO_FILE.is_file()


def test_the_welcome_screen_shows_the_logo(qapp):
    """The first thing a new user sees carries it too."""
    dialog = WelcomeDialog()
    assert not dialog.logo.pixmap().isNull()
    dialog.close()


@pytest.mark.parametrize("points", [1.0, 1.5])
def test_five_shortlist_rows_fit_under_the_logo(qapp, tmp_path, points):
    """At 1300 by 640, also with the larger font of Windows."""
    before = qapp.font()
    larger = qapp.font()
    larger.setPointSizeF(before.pointSizeF() * points)
    qapp.setFont(larger)
    names = [f"S{n}.AS" for n in range(8)]
    repo = PriceRepository.at_path(tmp_path / "logo.db")
    try:
        repo.upsert_instruments([Instrument("^AEX", "AEX Index", "index"),
                                 *(Instrument(n, n, "stock") for n in names)])
        repo.upsert_prices(
            [PriceRow(n, date(2026, 12, 28), 1, 2, 0.5, 1.5, 1.5, 10) for n in names])
        window = MainWindow(
            lambda: build_watchlist(repo, names),
            update_task=lambda progress, cancel: None,
            indicator_store=None,
            indexes=[IndexOverview("AEX", lambda: build_watchlist(repo))],
            watchlist_choice=WatchlistChoice(
                choices=lambda: list_choices(repo), current=lambda: names,
                save=lambda symbols: True),
            today=lambda: date(2026, 12, 29))
        window.resize(1300, 640)
        window.reload()
        window.show()
        QApplication.processEvents()
        assert window.height() == 640 and not window.start_page.logo.pixmap().isNull()
        table = window.table
        fifth = table.rowViewportPosition(4) + table.rowHeight(4)
        assert fifth <= table.viewport().height()
        window.close()
    finally:
        repo.close()
        qapp.setFont(before)


def test_the_build_and_installer_use_the_icon():
    """Both point at a file that is there."""
    spec = (ROOT / "packaging" / "aexapp.spec").read_text(encoding="utf-8")
    iss = (ROOT / "packaging" / "installer.iss").read_text(encoding="utf-8")
    assert '"logo" / "AI-mij.ico"' in spec and "icon=str(icon)" in spec
    assert "SetupIconFile=..\\src\\aexapp\\data\\logo\\AI-mij.ico" in iss
    assert (LOGO_DIR / "AI-mij.ico").is_file()
