"""Test that the application entry point wires everything together (offscreen Qt)."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp import app as app_module  # noqa: E402
from aexapp.settings import Settings  # noqa: E402
from aexapp.ui.main_window import MainWindow  # noqa: E402


def test_main_builds_window_from_stored_data(tmp_path, monkeypatch):
    """``main`` loads instruments, opens the repository and shows the window without error."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setenv("HOME", str(tmp_path))
    shown = []

    def start_without_network(self):
        """Reload only: no update thread, no network."""
        self.reload()
        shown.append(self.proxy.rowCount())
        self.show_index(0)
        shown.append(self.proxy.rowCount())

    monkeypatch.setattr(MainWindow, "start", start_without_network)
    monkeypatch.setattr(QApplication, "exec", lambda self: 0)
    shared = QApplication.instance() or QApplication([])  # Qt allows one per process
    monkeypatch.setattr("PySide6.QtWidgets.QApplication", lambda argv: shared)
    monkeypatch.setattr(app_module, "configure_logging", lambda *a, **k: None)
    monkeypatch.setattr(app_module, "shutdown_logging", lambda: None)

    assert app_module.main() == 0
    assert shown == [0, 31]  # no shortlist yet; the AEX lists all, even without prices


def test_self_check_passes_without_network(tmp_path, monkeypatch):
    """``--self-check`` starts the window on bundled data and exits 0."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    assert app_module.main(["--self-check"]) == 0


def test_self_check_reports_failure(monkeypatch):
    """A broken start gives exit code 1 instead of an exception."""
    monkeypatch.setattr(app_module, "load_instruments", lambda: [])
    assert app_module.self_check() == 1


@pytest.mark.parametrize("saved, argv, expected", [
    (False, [], False),
    (False, ["--software-rendering"], True),
    (True, [], True),
])
def test_main_applies_software_rendering(tmp_path, monkeypatch, saved, argv, expected):
    """``main`` turns software rendering on from the settings file or from the flag."""
    for name in ("XDG_DATA_HOME", "APPDATA", "HOME"):
        monkeypatch.setenv(name, str(tmp_path))
    monkeypatch.setattr(MainWindow, "start", lambda self: self.reload())
    monkeypatch.setattr(QApplication, "exec", lambda self: 0)
    shared = QApplication.instance() or QApplication([])  # Qt allows one per process
    monkeypatch.setattr("PySide6.QtWidgets.QApplication", lambda argv: shared)
    monkeypatch.setattr(app_module, "configure_logging", lambda *a, **k: None)
    monkeypatch.setattr(app_module, "shutdown_logging", lambda: None)
    used = []
    monkeypatch.setattr(app_module, "apply_rendering", used.append)
    if saved:
        Settings().set_software_rendering(True)
    assert app_module.main(argv) == 0
    assert used == [expected]
