"""Tests for the software rendering setting (offscreen Qt)."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pyqtgraph as pg  # noqa: E402
from PySide6.QtCore import QCoreApplication, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp import rendering  # noqa: E402
from aexapp.settings import Settings  # noqa: E402
from aexapp.ui.main_window import MainWindow, RenderingChoice  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


@pytest.fixture
def restore_rendering():
    """Put the global pyqtgraph and rendering state back after a test."""
    options = {k: pg.getConfigOption(k) for k in ("useOpenGL", "antialias")}
    yield
    pg.setConfigOptions(**options)
    rendering.antialiasing = True
    QCoreApplication.setAttribute(Qt.AA_UseSoftwareOpenGL, False)


def test_setting_defaults_to_off_and_is_saved(tmp_path):
    """Software rendering is off until chosen, and the choice survives a restart."""
    path = tmp_path / "settings.json"
    settings = Settings(path)
    assert settings.software_rendering is False
    assert settings.set_software_rendering(True) is True
    assert Settings(path).software_rendering is True
    settings.set_software_rendering(False)
    assert Settings(path).software_rendering is False


def test_invalid_setting_is_ignored(tmp_path, caplog):
    """A value that is not true or false falls back to normal rendering."""
    path = tmp_path / "settings.json"
    path.write_text('{"software_rendering": "yes"}', encoding="utf-8")
    assert Settings(path).software_rendering is False
    assert "software_rendering" in caplog.text


def test_software_mode_switches_pyqtgraph_and_qt(restore_rendering):
    """Software mode turns off OpenGL and antialiasing and asks Qt for its own renderer."""
    rendering.apply_rendering(True)
    assert pg.getConfigOption("useOpenGL") is False
    assert pg.getConfigOption("antialias") is False
    assert rendering.antialiasing is False
    assert QCoreApplication.testAttribute(Qt.AA_UseSoftwareOpenGL)


def test_normal_mode_is_smooth_and_leaves_qt_alone(restore_rendering):
    """Normal mode antialiases lines, keeps OpenGL off and does not touch Qt's renderer."""
    pg.setConfigOptions(antialias=False)
    rendering.apply_rendering(False)
    assert pg.getConfigOption("antialias") is True
    assert pg.getConfigOption("useOpenGL") is False
    assert rendering.antialiasing is True
    assert not QCoreApplication.testAttribute(Qt.AA_UseSoftwareOpenGL)


def test_checkbox_shows_saved_choice_and_saves_changes(qapp):
    """The checkbox starts at the saved value, saves a change and mentions the restart."""
    saved = []
    window = MainWindow(
        lambda: [],
        rendering_choice=RenderingChoice(lambda: True, lambda v: saved.append(v) or True),
    )
    assert window.rendering_box.isChecked()
    assert window.rendering_note.text() == ""
    window.rendering_box.setChecked(False)
    assert saved == [False]
    assert "Restart" in window.rendering_note.text()


def test_checkbox_reports_a_failed_save(qapp):
    """When the choice cannot be saved the note says it will not apply."""
    choice = RenderingChoice(lambda: False, lambda v: False)
    window = MainWindow(lambda: [], rendering_choice=choice)
    window.rendering_box.setChecked(True)
    assert "not apply" in window.rendering_note.text()


def test_checkbox_is_hidden_without_a_choice(qapp):
    """A window built without a rendering choice shows no checkbox."""
    window = MainWindow(lambda: [])
    window.show()
    assert not window.rendering_box.isVisible()
