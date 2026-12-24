"""Application entry point: ``python -m aexapp``."""

from __future__ import annotations

import logging
import sys

from aexapp.datasource import YahooDataSource
from aexapp.instruments import load_instruments
from aexapp.logsetup import configure_logging, shutdown_logging
from aexapp.paths import default_db_path, default_settings_path
from aexapp.refresh import refresh
from aexapp.repository import PriceRepository
from aexapp.settings import Settings
from aexapp.watchlist import build_watchlist

log = logging.getLogger(__name__)


def main() -> int:
    """Start the app: show stored data, then update it in the background.

    :returns: Process exit code.
    """
    from PySide6.QtWidgets import QApplication

    from aexapp.ui.main_window import MainWindow

    configure_logging()
    app = QApplication(sys.argv)
    instruments = load_instruments()
    repo = PriceRepository.at_path(default_db_path())
    repo.upsert_instruments(instruments)
    source = YahooDataSource()
    settings = Settings(default_settings_path())

    window = MainWindow(
        load_entries=lambda: build_watchlist(repo, settings.watchlist),
        update_task=lambda progress: refresh(source, repo, instruments, progress=progress),
    )
    window.show()
    window.start()
    code = app.exec()
    repo.close()
    shutdown_logging()
    return code
