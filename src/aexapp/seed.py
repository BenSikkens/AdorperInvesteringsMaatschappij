"""A starting database that ships with the installer, so the first start is instant.

The seed is an ordinary price database (``prices.db``) holding the full history of the
AEX and DAX and their stocks as of the day it was made. It is made once, on the builder's
machine, with ``python -m aexapp.seed build`` (needs the network) and included in the
packaged app under ``seed/prices.db``.

On start the app calls :func:`install_seed`. It copies the seed into the per-user data
folder **only if no database exists there yet**; it never touches an existing database,
so a reinstall or upgrade keeps the user's history. The normal refresh on start then
fetches the days since the seed was made (architecture rule 5).

Nothing here raises because of the seed: a missing, unreadable or empty seed is logged
and the app starts with an empty database, loading the history itself as before.

The seed holds market data only, no personal data. Yahoo's terms allow personal use,
so build the seed yourself and keep the installer that contains it to yourself.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from aexapp.history import ProgressCallback, load_history
from aexapp.instruments import core_instruments, load_instruments
from aexapp.logsetup import LEVELS, configure_logging
from aexapp.paths import default_db_path
from aexapp.repository import Instrument, PriceRepository

log = logging.getLogger(__name__)

#: Folder and file name of the seed inside the packaged app.
SEED_DIR_NAME = "seed"
SEED_FILE_NAME = "prices.db"


def seed_path() -> Path | None:
    """Return where the packaged app keeps its seed database.

    :returns: The path inside the frozen app folder, or ``None`` when the app is not
        packaged (a developer's checkout never seeds itself).
    """
    base = getattr(sys, "_MEIPASS", None) if getattr(sys, "frozen", False) else None
    return Path(base) / SEED_DIR_NAME / SEED_FILE_NAME if base else None


def install_seed(db_path: Path | None = None, seed: Path | None = None) -> bool:
    """Put the seed database in place if the user has no database yet.

    The seed is copied beside the target, checked by opening it through
    :class:`~aexapp.repository.PriceRepository` (it must hold prices), and only then
    moved into place, so an interrupted start cannot leave a half-copied database.

    :param db_path: The database the app will use; defaults to the per-user one.
    :param seed: The seed file; defaults to the one inside the packaged app.
    :returns: ``True`` if the seed was installed, ``False`` if there was nothing to do
        or it could not be used (the reason is logged; this never raises).
    """
    db_path = db_path or default_db_path()
    seed = seed or seed_path()
    if seed is None:
        return False
    try:
        if db_path.exists():
            log.debug("Database %s exists; the seed is not used", db_path)
            return False
        if not seed.is_file():
            log.info("No seed database at %s; the history will be downloaded", seed)
            return False
        return _copy_checked(seed, db_path)
    except Exception:  # noqa: BLE001 - a bad seed must never stop the app from starting
        log.exception("Could not install the seed database; the history will be downloaded")
        return False


def _copy_checked(seed: Path, db_path: Path) -> bool:
    """Copy ``seed`` next to ``db_path``, verify it, and move it into place.

    :returns: ``True`` when the database is in place.
    """
    import shutil

    db_path.parent.mkdir(parents=True, exist_ok=True)
    temp = db_path.with_name(db_path.name + ".seed-tmp")
    try:
        shutil.copyfile(seed, temp)
        repo = PriceRepository.at_path(temp)
        try:
            latest = repo.get_latest_date()
            symbols = len(repo.get_instruments())
        finally:
            repo.close()
        if latest is None:
            log.warning("The seed database %s holds no prices; not using it", seed)
            return False
        os.replace(temp, db_path)
    finally:
        try:
            temp.unlink(missing_ok=True)
        except OSError:
            log.warning("Could not remove the temporary file %s", temp)
    log.info("Installed the starting database: %d instruments, prices up to %s", symbols, latest)
    return True


def build_seed(
    out: Path,
    source,
    instruments: Sequence[Instrument] | None = None,
    *,
    progress: ProgressCallback | None = None,
    **load_options,
):
    """Make a seed database: the full history of every instrument, in a fresh file.

    An existing file at ``out`` is replaced.

    :param out: Where to write the seed database.
    :param source: The data source to download from.
    :param instruments: What to load; defaults to the bundled list without the optional
        indexes and their stocks.
    :param progress: Called as :func:`aexapp.history.load_history` documents.
    :param load_options: Further options for :func:`~aexapp.history.load_history`,
        for example ``pause`` and ``sleep`` in tests.
    :returns: The :class:`~aexapp.history.LoadReport` of the download.
    """
    out.parent.mkdir(parents=True, exist_ok=True)
    out.unlink(missing_ok=True)
    instruments = (list(instruments) if instruments is not None
                   else core_instruments(load_instruments()))
    repo = PriceRepository.at_path(out)
    try:
        repo.upsert_instruments(instruments)
        return load_history(source, repo, instruments, progress=progress, **load_options)
    finally:
        repo.close()


def main(argv: Sequence[str] | None = None) -> int:
    """Command line entry point: ``python -m aexapp.seed build``.

    :param argv: Arguments; defaults to ``sys.argv[1:]``.
    :returns: 0 if every instrument loaded, 1 if any failed (the file is then removed,
        so an incomplete seed is never packaged).
    """
    from aexapp.datasource import YahooDataSource
    from aexapp.history import format_report

    parser = argparse.ArgumentParser(
        prog="python -m aexapp.seed",
        description="Make the starting database that is packaged with the installer.",
    )
    parser.add_argument("command", choices=["build"])
    parser.add_argument(
        "--out", type=Path, default=Path("packaging") / SEED_DIR_NAME / SEED_FILE_NAME,
        help="seed file to write (default: packaging/seed/prices.db)")
    parser.add_argument("--log-level", choices=LEVELS)
    args = parser.parse_args(argv)
    configure_logging(args.log_level)

    def show(done: int, total: int, symbol: str, result) -> None:
        if result is None:
            print(f"[{done + 1}/{total}] {symbol} ...", end=" ", flush=True)
        elif result.ok:
            print(f"{result.rows} days")
        else:
            print(f"FAILED ({result.error})")

    report = build_seed(args.out, YahooDataSource(), progress=show)
    print(format_report(report))
    if report.failed:
        args.out.unlink(missing_ok=True)
        print("Some instruments failed, so no seed was kept. Wait a few minutes and run it again.")
        return 1
    print(f"Seed written to {args.out} ({args.out.stat().st_size / 1e6:.1f} MB).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
