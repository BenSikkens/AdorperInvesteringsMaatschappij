"""Per-user locations for the app's files (database, log, settings)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_DIR_NAME = "AexApp"
DB_FILE_NAME = "prices.db"
LOG_FILE_NAME = "aexapp.log"


def app_data_dir() -> Path:
    """Return the per-user data folder of the app.

    On Windows this is ``%APPDATA%\\AexApp``, outside the program folder so
    updates and reinstalls keep the data. Elsewhere it follows
    ``XDG_DATA_HOME``. The directory is not created here.

    :returns: Absolute path of the folder.
    """
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / APP_DIR_NAME


def default_db_path() -> Path:
    """Return the default database file path (``prices.db`` in the data folder)."""
    return app_data_dir() / DB_FILE_NAME


def default_log_path() -> Path:
    """Return the default log file path (``aexapp.log`` in the data folder)."""
    return app_data_dir() / LOG_FILE_NAME
