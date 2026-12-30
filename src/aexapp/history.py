"""Download daily history: the initial full load and the incremental update.

This module ties together the instrument list, a
:class:`~aexapp.datasource.DataSource` and the
:class:`~aexapp.repository.PriceRepository`.

- :func:`load_history` fetches all available history of every instrument.
- :func:`update_history` fetches only what is missing since the last stored
  day of each instrument (this is what runs when the app starts). It also
  re-fetches a few earlier days and, if Yahoo restated them (a split or a
  dividend changes the adjusted prices of all older days), reloads that
  instrument's whole history.

Each instrument is fetched with one request. A failure on one instrument is
recorded and the others still run.

Run from the command line with ``python -m aexapp.history`` (full load) or
``python -m aexapp.history --update`` (incremental update); both take the AEX and DAX
unless ``--all`` is given.
"""

from __future__ import annotations

import argparse
import logging
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from aexapp.datasource import DataSource, DataSourceError, EmptyResultError, YahooDataSource
from aexapp.instruments import core_instruments, load_instruments
from aexapp.logsetup import LEVELS, configure_logging
from aexapp.repository import Instrument, PriceRepository, PriceRow

log = logging.getLogger(__name__)

#: Start date used to ask for "everything"; providers return what they have.
EARLIEST_DATE = date(1980, 1, 1)

#: Pause between requests, to stay friendly to Yahoo's rate limits.
DEFAULT_PAUSE_SECONDS = 0.25

#: How many calendar days before the last stored day an update re-fetches, to
#: notice restated history. A week spans weekends and most holiday gaps.
OVERLAP_DAYS = 7

#: Relative difference above which a re-fetched price counts as restated.
RESTATEMENT_TOLERANCE = 1e-6


@dataclass(frozen=True)
class InstrumentResult:
    """Outcome of loading one instrument.

    :param symbol: The instrument's ticker.
    :param rows: Number of daily rows fetched and stored (0 on failure).
    :param new_rows: How many of those were days not stored before.
    :param error: ``None`` on success, otherwise a short message such as
        ``"EmptyResultError: no prices"``.
    :param error_type: Class name of the error (such as ``"RateLimitedError"``),
        or ``None`` on success.
    :param restated: Whether the source had changed older prices (a split or
        dividend), so the whole history of this instrument was reloaded.
    """

    symbol: str
    rows: int = 0
    new_rows: int = 0
    error: str | None = None
    error_type: str | None = None
    restated: bool = False

    @property
    def ok(self) -> bool:
        """Whether the instrument was loaded without error."""
        return self.error is None


@dataclass(frozen=True)
class LoadReport:
    """Summary of a whole load.

    :param results: One result per instrument, in the order they were loaded.
    :param cancelled: Whether the load was stopped on request; the instruments
        after the stop have no result.
    """

    results: tuple[InstrumentResult, ...]
    cancelled: bool = False

    @property
    def succeeded(self) -> list[InstrumentResult]:
        """Results of the instruments that loaded."""
        return [r for r in self.results if r.ok]

    @property
    def failed(self) -> list[InstrumentResult]:
        """Results of the instruments that failed."""
        return [r for r in self.results if not r.ok]

    @property
    def restated(self) -> list[InstrumentResult]:
        """Results of the instruments whose history was reloaded after a restatement."""
        return [r for r in self.results if r.restated]

    @property
    def total_rows(self) -> int:
        """Total number of daily rows fetched and stored."""
        return sum(r.rows for r in self.results)

    @property
    def total_new_rows(self) -> int:
        """Total number of days that were not stored before."""
        return sum(r.new_rows for r in self.results)


#: Called as ``progress(done, total, symbol, result)``. ``result`` is ``None``
#: just before ``symbol`` is fetched and the finished result right after, so
#: ``done`` counts completed instruments.
ProgressCallback = Callable[[int, int, str, "InstrumentResult | None"], None]


def load_history(
    source: DataSource,
    repo: PriceRepository,
    instruments: Sequence[Instrument],
    *,
    start: date = EARLIEST_DATE,
    end: date | None = None,
    progress: ProgressCallback | None = None,
    pause: float = DEFAULT_PAUSE_SECONDS,
    sleep: Callable[[float], None] = time.sleep,
    give_up_after: int | None = None,
    cancel: Callable[[], bool] | None = None,
) -> LoadReport:
    """Download and store the full history of each instrument.

    The instruments are stored first, then fetched one by one with a single
    request each. Errors from the data source are recorded in the report and
    do not stop the remaining instruments.

    :param source: Where prices come from.
    :param repo: Where prices are stored.
    :param instruments: Instruments to load, in order.
    :param start: First day to ask for; the default asks for everything.
    :param end: Last day to ask for; defaults to today.
    :param progress: Optional callback, see :data:`ProgressCallback`.
    :param pause: Seconds to wait between requests.
    :param give_up_after: Stop contacting the source after this many
        ``SourceUnavailableError`` results in a row; the remaining instruments
        are reported as skipped. ``None`` always tries every instrument.
    :param sleep: Function used to wait; tests pass a stub.
    :param cancel: Asked before each instrument; when it returns ``True`` the load
        stops there. What was stored stays, and the report says ``cancelled``.
    :returns: A :class:`LoadReport` listing successes and failures.
    """
    return _run(
        source, repo, instruments, lambda last: start, end, progress, pause, sleep, give_up_after,
        cancel=cancel,
    )


def update_history(
    source: DataSource,
    repo: PriceRepository,
    instruments: Sequence[Instrument],
    *,
    end: date | None = None,
    progress: ProgressCallback | None = None,
    pause: float = DEFAULT_PAUSE_SECONDS,
    sleep: Callable[[float], None] = time.sleep,
    give_up_after: int | None = None,
    cancel: Callable[[], bool] | None = None,
) -> LoadReport:
    """Fetch only the days missing since each instrument's last stored day.

    An instrument with no stored prices gets its full history. Otherwise the
    request starts at the last stored day, not the day after, because that
    day may have been stored before the market closed and the new values
    replace it. An answer with no prices at all (nothing new yet, a weekend or
    a holiday) counts as up to date, not as a failure. Running it twice in a
    row changes nothing the second time.

    The request also reaches :data:`OVERLAP_DAYS` days further back. If the
    close or adjusted close of any of those older days differs from what is
    stored, the source restated its history (split or dividend) and the whole
    history of that instrument is fetched and stored again.

    :param source: Where prices come from.
    :param repo: Where prices are stored.
    :param instruments: Instruments to update, in order.
    :param end: Last day to ask for; defaults to today.
    :param progress: Optional callback, see :data:`ProgressCallback`.
    :param pause: Seconds to wait between requests.
    :param give_up_after: Stop contacting the source after this many
        ``SourceUnavailableError`` results in a row; the remaining instruments
        are reported as skipped. ``None`` always tries every instrument.
    :param sleep: Function used to wait; tests pass a stub.
    :param cancel: Asked before each instrument; when it returns ``True`` the update
        stops there. What was stored stays, and the report says ``cancelled``.
    :returns: A :class:`LoadReport`; ``new_rows`` counts days not stored before.
    """
    def start_for(last: date | None) -> date:
        return EARLIEST_DATE if last is None else last - timedelta(days=OVERLAP_DAYS)

    return _run(
        source, repo, instruments, start_for, end, progress, pause, sleep, give_up_after,
        detect_restatement=True, cancel=cancel,
    )


def _run(
    source: DataSource,
    repo: PriceRepository,
    instruments: Sequence[Instrument],
    start_for: Callable[[date | None], date],
    end: date | None,
    progress: ProgressCallback | None,
    pause: float,
    sleep: Callable[[float], None],
    give_up_after: int | None = None,
    detect_restatement: bool = False,
    cancel: Callable[[], bool] | None = None,
) -> LoadReport:
    """Fetch and store each instrument, collecting per-instrument results.

    :param start_for: Maps an instrument's last stored date (``None`` if it
        has none) to the first day to request.
    :param detect_restatement: Compare re-fetched older days with the stored
        ones and reload the whole history when they differ.
    :param cancel: Asked before each instrument; ``True`` stops the run.
    """
    end = end or date.today()
    total = len(instruments)
    repo.upsert_instruments(instruments)
    results: list[InstrumentResult] = []
    unavailable_in_a_row = 0
    for done, instrument in enumerate(instruments):
        if cancel and cancel():
            log.info("Load cancelled after %d of %d instruments", done, total)
            return LoadReport(tuple(results), cancelled=True)
        symbol = instrument.symbol
        if progress:
            progress(done, total, symbol, None)
        if give_up_after and unavailable_in_a_row >= give_up_after:
            result = InstrumentResult(
                symbol,
                error="SourceUnavailableError: skipped, data source unavailable",
                error_type="SourceUnavailableError",
            )
            results.append(result)
            if progress:
                progress(done + 1, total, symbol, result)
            continue
        if done and pause:
            sleep(pause)
        last = repo.get_last_date(symbol)
        start = start_for(last)
        try:
            if start > end or (detect_restatement and last is not None and last > end):
                rows = []
            else:
                try:
                    rows = source.fetch_daily(symbol, start, end)
                except EmptyResultError:
                    if last is None:
                        raise
                    rows = []  # nothing new since the last stored day
            restated = False
            if (
                detect_restatement
                and last is not None
                and _is_restated(repo, symbol, start, last, rows)
            ):
                log.info("%s: history was restated (split or dividend); reloading it", symbol)
                rows = source.fetch_daily(symbol, EARLIEST_DATE, end)
                restated = True
            repo.upsert_prices(rows)
            new = sum(1 for r in rows if last is None or r.date > last)
            result = InstrumentResult(symbol, rows=len(rows), new_rows=new, restated=restated)
        except DataSourceError as exc:
            result = InstrumentResult(
                symbol, error=f"{type(exc).__name__}: {exc}", error_type=type(exc).__name__
            )
        if result.ok:
            log.info("%s: fetched %d rows, %d new", symbol, result.rows, result.new_rows)
        else:
            log.warning("%s: %s", symbol, result.error)
        unavailable_in_a_row = (
            unavailable_in_a_row + 1 if result.error_type == "SourceUnavailableError" else 0
        )
        results.append(result)
        if progress:
            progress(done + 1, total, symbol, result)
    return LoadReport(tuple(results))


def _is_restated(
    repo: PriceRepository, symbol: str, start: date, last: date, fetched: Sequence[PriceRow]
) -> bool:
    """Tell whether fetched days before ``last`` differ from the stored ones.

    The last stored day itself is ignored: it may have been stored before the
    market closed, and the update overwrites it anyway.

    :param start: First day that was requested.
    :param last: Last stored day.
    :param fetched: Rows the source returned.
    """
    stored = {r.date: r for r in repo.get_prices([symbol], start, last)}
    for row in fetched:
        old = stored.get(row.date)
        if old is None or row.date >= last:
            continue
        for new_value, old_value in ((row.close, old.close), (row.adj_close, old.adj_close)):
            if new_value is None or old_value is None:
                continue
            if abs(new_value - old_value) > RESTATEMENT_TOLERANCE * abs(old_value):
                return True
    return False


def format_report(report: LoadReport) -> str:
    """Render a report as text, listing every failure.

    :param report: The report to describe.
    :returns: A multi-line summary.
    """
    lines = [
        f"Loaded {len(report.succeeded)} of {len(report.results)} instruments, "
        f"{report.total_rows} daily rows ({report.total_new_rows} new)."
    ]
    if report.failed:
        lines.append(f"{len(report.failed)} failed:")
        lines.extend(f"  {r.symbol}: {r.error}" for r in report.failed)
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """Command line entry point: load or update history in the database.

    :param argv: Arguments; defaults to ``sys.argv[1:]``.
    :returns: Exit code: 0 when everything loaded, 1 when any instrument failed.
    """
    parser = argparse.ArgumentParser(
        prog="python -m aexapp.history",
        description="Download the full daily history of the AEX and DAX and their stocks.",
    )
    parser.add_argument(
        "--update", action="store_true", help="fetch only days missing since the last stored day"
    )
    parser.add_argument(
        "--log-level", choices=LEVELS, help="log level (default: INFO or $AEXAPP_LOG_LEVEL)"
    )
    parser.add_argument("--db", type=Path, help="SQLite file (default: per-user data folder)")
    parser.add_argument(
        "--all", action="store_true",
        help="also the optional indexes and their stocks (about a thousand instruments)")
    parser.add_argument("--instruments", type=Path, help="CSV file (default: bundled list)")
    args = parser.parse_args(argv)
    log_path = configure_logging(args.log_level)

    repo = PriceRepository.at_path(args.db) if args.db else PriceRepository()
    instruments = load_instruments(args.instruments)
    if not (args.all or args.instruments):
        instruments = core_instruments(instruments)

    def show(done: int, total: int, symbol: str, result: InstrumentResult | None) -> None:
        if result is None:
            print(f"[{done + 1}/{total}] {symbol} ...", end=" ", flush=True)
        elif result.ok:
            print(f"{result.rows} days ({result.new_rows} new)")
        else:
            print(f"FAILED ({result.error})")

    run = update_history if args.update else load_history
    report = run(YahooDataSource(), repo, instruments, progress=show)
    repo.close()
    print(format_report(report))
    print(f"Log file: {log_path}")
    return 1 if report.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
