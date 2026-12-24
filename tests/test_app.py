"""Test that the application entry point wires everything together (offscreen Qt)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp import app as app_module  # noqa: E402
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

    monkeypatch.setattr(MainWindow, "start", start_without_network)
    monkeypatch.setattr(QApplication, "exec", lambda self: 0)
    monkeypatch.setattr(app_module, "configure_logging", lambda *a, **k: None)
    monkeypatch.setattr(app_module, "shutdown_logging", lambda: None)

    assert app_module.main() == 0
    assert shown == [26]  # every bundled instrument is listed, even without prices


def test_self_check_passes_without_network(tmp_path, monkeypatch):
    """``--self-check`` starts the window on bundled data and exits 0."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    assert app_module.main(["--self-check"]) == 0


def test_self_check_reports_failure(monkeypatch):
    """A broken start gives exit code 1 instead of an exception."""
    monkeypatch.setattr(app_module, "load_instruments", lambda: [])
    assert app_module.self_check() == 1
