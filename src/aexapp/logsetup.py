"""Logging to a file in the per-user data folder.

Call :func:`configure_logging` once at program start. Everything logged under
the ``aexapp`` logger then goes to a rotating file (``aexapp.log`` in
the per-user data folder, see :func:`aexapp.paths.app_data_dir`). Technical
details belong in this log; the UI only shows plain-language messages.

The level comes from the ``level`` argument, otherwise from the
``AEXAPP_LOG_LEVEL`` environment variable (``DEBUG``, ``INFO``, ``WARNING``,
``ERROR``), otherwise ``INFO``.
"""

from __future__ import annotations

import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from aexapp.paths import default_log_path

LOGGER_NAME = "aexapp"
LEVEL_ENV_VAR = "AEXAPP_LOG_LEVEL"
DEFAULT_LEVEL = logging.INFO
MAX_BYTES = 1_000_000
BACKUP_COUNT = 3
FORMAT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"
LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")

_HANDLER_MARK = "_aexapp_handler"


def parse_level(value: str | int | None) -> int:
    """Convert a level name or number to a ``logging`` level.

    :param value: ``"debug"``, ``"INFO"``, a number, or ``None`` for the default.
    :returns: The numeric level; an unknown name gives the default level.
    """
    if value is None or value == "":
        return DEFAULT_LEVEL
    if isinstance(value, int):
        return value
    name = value.strip().upper()
    return getattr(logging, name) if name in LEVELS else DEFAULT_LEVEL


def configure_logging(
    level: str | int | None = None,
    path: Path | None = None,
    *,
    console: bool = False,
) -> Path:
    """Send ``aexapp`` log records to a rotating file.

    Safe to call more than once: the previous handlers of this function are
    replaced. Uncaught exceptions are also written to the log.

    :param level: Level name or number; see the module docstring for the default.
    :param path: Log file; defaults to ``aexapp.log`` in the per-user data folder.
    :param console: Also print to standard error.
    :returns: The log file path.
    """
    path = Path(path) if path else default_log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    numeric = parse_level(level if level is not None else os.environ.get(LEVEL_ENV_VAR))

    logger = logging.getLogger(LOGGER_NAME)
    shutdown_logging()
    logger.setLevel(numeric)
    handlers: list[logging.Handler] = [
        RotatingFileHandler(path, maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT, encoding="utf-8")
    ]
    if console:
        handlers.append(logging.StreamHandler())
    for handler in handlers:
        handler.setFormatter(logging.Formatter(FORMAT))
        setattr(handler, _HANDLER_MARK, True)
        logger.addHandler(handler)
    sys.excepthook = _log_uncaught
    logger.info("Logging started (level %s, file %s)", logging.getLevelName(numeric), path)
    return path


def shutdown_logging() -> None:
    """Remove and close the handlers added by :func:`configure_logging`."""
    logger = logging.getLogger(LOGGER_NAME)
    for handler in list(logger.handlers):
        if getattr(handler, _HANDLER_MARK, False):
            logger.removeHandler(handler)
            handler.close()


def _log_uncaught(exc_type, exc, tb) -> None:
    """Write an uncaught exception to the log, then call the default hook."""
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc, tb)
        return
    logging.getLogger(LOGGER_NAME).critical("Uncaught exception", exc_info=(exc_type, exc, tb))
    sys.__excepthook__(exc_type, exc, tb)
