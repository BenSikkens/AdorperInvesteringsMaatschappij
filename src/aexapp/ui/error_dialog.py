"""Plain-language error dialog and a hook that keeps stack traces out of the UI.

Any error that nothing else catches would normally print a stack trace to a
console the user never sees, or end the program silently. :func:`install_exception_hook`
sends the details to the log file instead and shows a short message that says
what to do and where the log is.
"""

from __future__ import annotations

import logging
import sys
import threading
from pathlib import Path

from PySide6.QtWidgets import QApplication, QMessageBox

from aexapp.branding import SHORT_NAME
from aexapp.paths import default_log_path

log = logging.getLogger(__name__)

#: Log file named in messages; set by :func:`install_exception_hook`.
_log_path: Path | None = None

#: Shown when an action fails for a reason the app did not expect.
UNEXPECTED = (
    "Something went wrong. What you were doing may not have worked; "
    "you can try again or restart the app."
)
#: Shown when the app cannot even open its window.
CANNOT_START = (
    "The app could not start. Please restart it; if this keeps happening, tell the developer."
)


def error_text(headline: str, log_path: Path | None = None) -> tuple[str, str]:
    """Build the two parts of the message: what happened and where the details are.

    :param headline: What went wrong, in plain words (no exception names).
    :param log_path: Log file; defaults to the one given to
        :func:`install_exception_hook`, else the per-user log file.
    :returns: ``(headline, details)``; the details name the log file.
    """
    path = log_path or _log_path or default_log_path()
    return headline, f"Technical details were saved in the log file:\n{path}"


def show_error(headline: str = UNEXPECTED, log_path: Path | None = None) -> None:
    """Show a plain-language error box, if there is a Qt application to show it in.

    :param headline: What went wrong, in plain words.
    :param log_path: Log file to point at; defaults to the per-user log file.
    """
    if QApplication.instance() is None:
        return
    text, details = error_text(headline, log_path)
    box = QMessageBox(QMessageBox.Critical, SHORT_NAME, text)
    box.setInformativeText(details)
    box.exec()


def install_exception_hook(log_path: Path | None = None) -> None:
    """Log uncaught errors (main thread and other threads) and show a plain message.

    :param log_path: The log file in use, so the message points at the right file.

    ``KeyboardInterrupt`` is left alone. While one message is open, further
    errors are only logged, so a repeating error cannot pile up dialogs.
    """
    global _log_path
    _log_path = log_path
    showing = False

    def report(exc_type, exc, tb) -> None:
        nonlocal showing
        log.critical("Unhandled error", exc_info=(exc_type, exc, tb))
        if showing:
            return
        showing = True
        try:
            show_error()
        finally:
            showing = False

    def on_main(exc_type, exc, tb) -> None:
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc, tb)
            return
        report(exc_type, exc, tb)

    def on_thread(args) -> None:
        if args.exc_type is SystemExit:
            return
        # Qt widgets may only be used from the main thread: just log here.
        log.critical(
            "Unhandled error in thread %s", args.thread and args.thread.name,
            exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
        )

    sys.excepthook = on_main
    threading.excepthook = on_thread
