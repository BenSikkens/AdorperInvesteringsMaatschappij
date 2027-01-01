"""Application entry point: ``python -m aexapp``."""

from __future__ import annotations

import logging
import sys
import tempfile
from collections.abc import Sequence
from datetime import date, timedelta
from pathlib import Path

from aexapp.branding import SHORT_NAME
from aexapp.datasource import YahooDataSource
from aexapp.download import pick, split_unused, unused_indexes
from aexapp.export import export_prices
from aexapp.instruments import load_instruments
from aexapp.logsetup import configure_logging, shutdown_logging
from aexapp.paths import default_db_path, default_settings_path
from aexapp.refresh import refresh
from aexapp.rendering import apply_rendering
from aexapp.repository import PriceRepository, PriceRow
from aexapp.seed import install_seed, seed_path
from aexapp.settings import Settings
from aexapp.ui.error_dialog import CANNOT_START, install_exception_hook, show_error
from aexapp.ui.logo import app_icon, logo_label
from aexapp.ui.preparing import show_preparing
from aexapp.ui.theme import apply_theme, load_fonts
from aexapp.watchlist import build_watchlist, list_choices

log = logging.getLogger(__name__)


def main(argv: Sequence[str] | None = None) -> int:
    """Start the app: show stored data, then update it in the background.

    :param argv: Command-line arguments without the program name. ``--self-check``
        starts the app against an empty temporary database without network,
        then exits (used to test the packaged build). ``--software-rendering``
        forces software rendering for this run, for example when the window is
        too broken to reach the setting.
    :returns: Process exit code.
    """
    args = list(sys.argv[1:] if argv is None else argv)
    if "--self-check" in args:
        return self_check()
    from PySide6.QtWidgets import QApplication

    log_path = configure_logging()
    settings = Settings(default_settings_path())
    apply_rendering(settings.software_rendering or "--software-rendering" in args)
    app = QApplication(sys.argv[:1])
    app.setApplicationName(SHORT_NAME)
    app.setWindowIcon(app_icon())
    apply_theme(app)
    install_exception_hook(log_path)
    try:
        install_seed(default_db_path())  # first start only; never raises
        notice = []
        repo = PriceRepository.at_path(
            default_db_path(), preparing=lambda: notice.append(show_preparing()))
        for widget in notice:
            widget.close()
        window = _build_window(repo, settings)
    except Exception:  # noqa: BLE001 - logged, and the user gets a plain message
        log.exception("The app could not start")
        show_error(CANNOT_START)
        shutdown_logging()
        return 1
    window.show()
    window.start()
    code = app.exec()
    repo.close()
    shutdown_logging()
    return code


def _build_window(repo: PriceRepository, settings: Settings):
    """Wire the repository, data source and settings into the main window.

    :param repo: Where prices are stored.
    :param settings: The user's saved preferences.
    :returns: The (not yet shown) main window.
    """
    from aexapp.chartdata import IndicatorSettings
    from aexapp.ui.chart_panels import ChartPanelsMainWindow, LayoutChoice
    from aexapp.ui.chart_window import IndicatorStore
    from aexapp.ui.custom_store import CustomStore
    from aexapp.ui.indicator_guide import LanguageChoice
    from aexapp.ui.main_window import (
        DownloadChoice,
        ExportChoice,
        FoldChoice,
        IndexChoice,
        IndexOverview,
        RenderingChoice,
        WatchlistChoice,
    )
    from aexapp.watchlist import benchmarks_for, index_members

    instruments = load_instruments()
    repo.upsert_instruments(instruments)
    source = YahooDataSource()
    regions = {i.symbol: i.region for i in instruments if i.type == "index"}
    optional = {i.symbol for i in instruments if i.optional}
    indexes = [
        IndexOverview(label, lambda symbols=symbols: build_watchlist(
            repo, symbols, benchmarks_for(instruments, symbols[0])), len(symbols) - 1,
            tuple(symbols), regions[symbols[0]])
        for label, symbols in index_members(instruments)
    ]

    def save_unused(unused: set[str]) -> bool:
        unticked, added = split_unused(optional, unused)
        saved = settings.set_unused_indexes(unticked)
        return settings.set_added_indexes(added) and saved
    return ChartPanelsMainWindow(
        load_entries=lambda: build_watchlist(
            repo, settings.watchlist, benchmarks_for(instruments)),
        download_choice=DownloadChoice(
            task=lambda symbols: lambda progress, cancel: refresh(
                source, repo, pick(instruments, symbols), progress=progress, cancel=cancel
            ),
            skipped=lambda: settings.startup_skip,
            save=settings.set_startup_skip,
        ),
        index_choice=IndexChoice(
            unused=lambda: unused_indexes(
                optional, settings.unused_indexes, settings.added_indexes),
            save=save_unused,
        ),
        fold_choice=FoldChoice(
            folded=lambda: settings.shortlist_folded,
            save=settings.set_shortlist_folded,
        ),
        export_choice=ExportChoice(
            export=lambda path, symbols: export_prices(repo, path, symbols)
        ),
        show_welcome=True,
        indexes=indexes,
        load_markets=lambda symbols: build_watchlist(repo, symbols),
        stale_after_days=lambda: settings.stale_after_days,
        load_prices=lambda symbol: repo.get_prices([symbol]),
        newest_date=lambda symbols: max(repo.get_latest_dates(symbols).values(), default=None),
        watchlist_choice=WatchlistChoice(
            choices=lambda: list_choices(repo),
            current=lambda: settings.watchlist,
            save=settings.set_watchlist,
        ),
        rendering_choice=RenderingChoice(
            current=lambda: settings.software_rendering,
            save=settings.set_software_rendering,
        ),
        indicator_store=IndicatorStore(
            load=lambda: IndicatorSettings.from_dict(settings.indicators),
            save=lambda chosen: settings.set_indicators(chosen.to_dict()),
        ),
        custom_store=CustomStore(
            load=lambda: settings.custom_indicators,
            save=settings.set_custom_indicators,
            damaged=lambda: settings.damaged_custom_indicators,
        ),
        layout_choice=LayoutChoice(load=lambda: settings.chart_layout,
                                   save=settings.set_chart_layout),
        language_choice=LanguageChoice(load=lambda: settings.language,
                                       save=settings.set_language),
    )


def self_check() -> int:
    """Check that the app can start: window, chart, bundled data and storage, no network.

    Uses a temporary database. The result is the exit code, because the packaged
    app has no console to print to.

    :returns: 0 if everything works, 1 if not.
    """
    from PySide6.QtWidgets import QApplication

    from aexapp.ui.chart_window import ChartWindow
    from aexapp.ui.main_window import MainWindow

    try:
        _app = QApplication.instance() or QApplication(sys.argv[:1])
        instruments = load_instruments()
        with tempfile.TemporaryDirectory() as tmp:
            repo = PriceRepository.at_path(Path(tmp) / "check.db")
            repo.upsert_instruments(instruments)
            window = MainWindow(lambda: build_watchlist(repo))
            window.reload()
            rows = window.proxy.rowCount()
            repo.close()
            seed = seed_path()
            if seed is not None and seed.is_file():  # packaged with a starting database
                if not install_seed(Path(tmp) / "seeded.db", seed):
                    log.error("The packaged seed database cannot be used")
                    return 1
        chart = ChartWindow("TEST", "Test", [
            PriceRow("TEST", date(2026, 1, 1) + timedelta(days=i), 1, 2, 0.5, 1.5, 1.5, 100)
            for i in range(5)
        ])
        if app_icon().isNull() or logo_label(100).pixmap().isNull() or not load_fonts():
            log.error("The logo images or the heading font are missing")
            return 1
        return 0 if rows == len(instruments) and rows > 0 and len(chart.bars) == 5 else 1
    except Exception:  # noqa: BLE001 - the exit code is the report
        log.exception("Self-check failed")
        return 1
