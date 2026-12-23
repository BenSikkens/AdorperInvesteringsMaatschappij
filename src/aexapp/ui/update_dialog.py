"""Progress dialog that runs a data update in a background thread.

The dialog keeps the window responsive while prices download: the work runs
in a :class:`QThread` and reports back with Qt signals. It knows nothing about
the database or the data provider; it is given a callable that does the work.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QProgressDialog, QWidget

log = logging.getLogger(__name__)

#: The work to run: called with a ``progress(done, total, symbol, result)``
#: callback (see :data:`aexapp.history.ProgressCallback`), returns a report.
UpdateTask = Callable[[Callable[..., None]], object]


class UpdateWorker(QThread):
    """Run an :data:`UpdateTask` off the UI thread.

    :param task: The work to run.
    :param parent: Optional Qt parent.
    """

    #: Emitted as ``(done, total, symbol)`` when an instrument starts or ends.
    progressed = Signal(int, int, str)
    #: Emitted with the task's return value when it finishes.
    succeeded = Signal(object)
    #: Emitted with a message when the task raises an unexpected error.
    crashed = Signal(str)

    def __init__(self, task: UpdateTask, parent: QWidget | None = None) -> None:
        """Store the task."""
        super().__init__(parent)
        self._task = task

    def run(self) -> None:
        """Execute the task and emit the outcome (called by Qt in the new thread)."""
        try:
            report = self._task(lambda done, total, symbol, result: self.progressed.emit(
                done, total, symbol
            ))
        except Exception as exc:  # noqa: BLE001 - logged, never silent
            log.exception("Background update crashed")
            self.crashed.emit(f"{type(exc).__name__}: {exc}")
        else:
            self.succeeded.emit(report)


class UpdateProgressDialog(QProgressDialog):
    """Modal-free progress bar for a data update.

    After :meth:`start`, the bar advances per instrument and the dialog closes
    itself when the update ends. Read :attr:`report` or :attr:`error` afterwards.

    :param task: The work to run, see :data:`UpdateTask`.
    :param parent: Optional Qt parent.
    """

    #: Emitted once, when the update has ended (successfully or not).
    finished_update = Signal()

    def __init__(self, task: UpdateTask, parent: QWidget | None = None) -> None:
        """Create the dialog and its worker without starting it."""
        super().__init__("Updating prices...", None, 0, 0, parent)
        self.setWindowTitle("Update")
        self.setMinimumDuration(0)
        self.setAutoClose(False)
        self.setAutoReset(False)
        #: Instruments completed so far (what the bar shows).
        self.done = 0
        #: The task's result once finished, otherwise ``None``.
        self.report: object | None = None
        #: Error message if the task crashed, otherwise ``None``.
        self.error: str | None = None
        self._worker = UpdateWorker(task, self)
        self._worker.progressed.connect(self._on_progress)
        self._worker.succeeded.connect(self._on_success)
        self._worker.crashed.connect(self._on_crash)
        self._worker.finished.connect(self._on_finished)

    def start(self) -> None:
        """Show the dialog and start the update in the background."""
        self.show()
        self._worker.start()

    def wait(self) -> None:
        """Block until the worker thread has ended (used by tests and on exit)."""
        self._worker.wait()

    def _on_progress(self, done: int, total: int, symbol: str) -> None:
        """Move the bar and name the instrument being processed."""
        self.done = done
        self.setMaximum(total)
        self.setValue(done)
        self.setLabelText(f"Updating {symbol}  ({min(done + 1, total)} of {total})")

    def _on_success(self, report: object) -> None:
        """Keep the finished report."""
        self.report = report

    def _on_crash(self, message: str) -> None:
        """Keep the error message."""
        self.error = message

    def _on_finished(self) -> None:
        """Hide the dialog and tell listeners the update has ended."""
        self.hide()
        self.finished_update.emit()
