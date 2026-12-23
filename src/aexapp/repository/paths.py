"""Location of the database file."""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_DIR_NAME = "AexApp"
DB_FILE_NAME = "prices.db"


def default_db_path() -> Path:
    """Return the default database path for this operating system.

    On Windows this is ``%APPDATA%\\AexApp\\prices.db``, so updates and
    reinstalls keep the history. Elsewhere it follows ``XDG_DATA_HOME``.
    The directory is not created here.

    :returns: Absolute path of the database file.
    """
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / APP_DIR_NAME / DB_FILE_NAME
