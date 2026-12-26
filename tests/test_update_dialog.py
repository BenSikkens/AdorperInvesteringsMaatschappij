"""Tests for the background update dialog (run headless with the offscreen Qt platform)."""

import os
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.ui.update_dialog import UpdateProgressDialog  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def run_dialog(dialog):
    """Start the dialog and spin the event loop until it reports it has finished.

    :returns: How many 10 ms timer ticks the UI thread handled meanwhile.
    """
    loop = QEventLoop()
    ticks = []
    timer = QTimer()
    timer.timeout.connect(lambda: ticks.append(1))
    timer.start(10)
    dialog.finished_update.connect(loop.quit)
    QTimer.singleShot(10_000, loop.quit)  # safety net
    dialog.start()
    loop.exec()
    timer.stop()
    dialog.wait()
    return len(ticks)


def test_progress_bar_follows_the_task_and_ui_stays_responsive(qapp):
    """Advance the bar per instrument while the UI thread keeps handling events."""
    def task(progress, cancel):
        for done, symbol in enumerate(["A", "B", "C"]):
            progress(done, 3, symbol, None)
            time.sleep(0.15)  # a slow download
            progress(done + 1, 3, symbol, "result")
        return "report"

    dialog = UpdateProgressDialog(task)
    ticks = run_dialog(dialog)

    assert dialog.report == "report"
    assert dialog.error is None
    assert dialog.maximum() == 3
    assert dialog.done == 3
    # The task took about 0.45 s; a blocked UI thread would have seen ~0 ticks.
    assert ticks >= 15


def test_label_names_the_current_instrument(qapp):
    """Show which instrument is being updated."""
    labels = []

    def task(progress, cancel):
        progress(1, 3, "ASML.AS", None)
        time.sleep(0.1)
        return None

    dialog = UpdateProgressDialog(task)
    original = dialog.setLabelText
    dialog.setLabelText = lambda text: (labels.append(text), original(text))
    run_dialog(dialog)
    assert labels == ["Updating ASML.AS  (2 of 3)"]


def test_crash_is_reported_not_swallowed(qapp):
    """Keep the error message when the task raises, and still finish."""

    def task(progress, cancel):
        raise RuntimeError("boom")

    dialog = UpdateProgressDialog(task)
    run_dialog(dialog)
    assert dialog.report is None
    assert dialog.error == "RuntimeError: boom"
