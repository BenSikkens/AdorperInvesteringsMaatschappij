"""Tests for the app's own name: windows, welcome screen, installer and data folder."""

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp import branding, paths  # noqa: E402
from aexapp.ui import error_dialog  # noqa: E402
from aexapp.ui.main_window import MainWindow  # noqa: E402
from aexapp.ui.welcome_dialog import WelcomeDialog  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ISS = (ROOT / "packaging" / "installer.iss").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def qapp():
    """Return the one Qt application of the test run.

    :returns: The application.
    """
    return QApplication.instance() or QApplication([])


def test_the_main_window_shows_both_names(qapp):
    """The main window title has the short and the full name."""
    window = MainWindow(load_entries=list, update_task=lambda progress, cancel: None)
    assert window.windowTitle() == "AI-mij - Adorper Investerings Maatschappij"
    window.close()


def test_the_welcome_screen_shows_both_names(qapp):
    """The first thing a new user reads names the app, and still says which indexes it follows."""
    welcome = WelcomeDialog()
    text = welcome.text.text()
    assert branding.APP_NAME in text and branding.SHORT_NAME in text
    assert "such as the AEX and DAX" in text


def test_error_boxes_carry_the_short_name(qapp, monkeypatch, tmp_path):
    """An error box is titled with the short name, not with "AEX"."""
    titles = []

    class Box(error_dialog.QMessageBox):
        """Record the title instead of showing the box."""

        def exec(self):
            """Note the title and close at once."""
            titles.append(self.windowTitle())
            return 0

    monkeypatch.setattr(error_dialog, "QMessageBox", Box)
    error_dialog.show_error("Oops", tmp_path / "log")
    # macOS does not give message boxes a title.
    assert titles in (["AI-mij"], [""])


def test_installer_uses_the_new_name():
    """Shortcut, program list and setup file carry the new name."""
    assert f'#define AppName "{branding.SHORT_NAME}"' in ISS
    assert f'#define AppFullName "{branding.APP_NAME}"' in ISS
    assert "AppPublisher={#AppFullName}" in ISS
    assert "UninstallDisplayName={#AppName} ({#AppFullName})" in ISS


def test_upgrade_removes_what_carried_the_old_name():
    """Installing over AexApp leaves no old program file or shortcut behind."""
    section = ISS.split("[InstallDelete]")[1].split("\n[")[0]
    for old in ("{app}\\AexApp.exe", "{autoprograms}\\AexApp.lnk", "{autodesktop}\\AexApp.lnk"):
        assert f'Name: "{old}"' in section


def test_the_installed_app_keeps_its_identity_and_its_data():
    """Same AppId (one entry in the program list) and same data folder (nothing is lost)."""
    assert "AppId={{5B0E2C1A-7D4F-4E8B-9C36-AE0A11D0C7F2}" in ISS
    assert paths.APP_DIR_NAME == "AexApp"
