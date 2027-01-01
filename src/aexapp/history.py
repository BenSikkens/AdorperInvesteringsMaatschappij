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

Each instrument is fetched with one request, up to :data:`MAX_PARALLEL` of them at the
same time. Only the fetching runs in other threads: everything read from or written to the
repository, and every progress call, happens in the caller's thread. A failure on one
instrument is recorded and the others still run. When the source says there are too many
requests, the download waits, goes on one at a time and tries each such instrument once
more.

Run from the command line with ``python -m aexapp.history`` (full load) or
``python -m aexapp.history --update`` (incremental update); both take the AEX and DAX
unless ``--all`` is given.
"""

from __future__ import annotations

import argparse
import logging
import time
from collections import deque
from collections.abc import Callable, Sequence
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from aexapp.datasource import (
    DataSource,
    DataSourceError,
    EmptyResultError,
    RateLimitedError,
    YahooDataSource,
)
from aexapp.instruments import core_instruments, load_instruments
from aexapp.logsetup import LEVELS, configure_logging
from aexapp.repository import Instrument, PriceRepository, PriceRow

log = logging.getLogger(__name__)

#: Start date used to ask for "everything"; providers return what they have.
EARLIEST_DATE = date(1980, 1, 1)

#: Pause between requests, to stay friendly to Yahoo's rate limits.
DEFAULT_PAUSE_SECONDS = 0.25

#: How many instruments are fetched at the same time.
MAX_PARALLEL = 4

#: How long to wait when the source says there are too many requests.
RATE_LIMIT_WAIT_SECONDS = 30.0

#: How often that wait looks whether the user asked to stop.
_WAIT_STEP_SECONDS = 0.5

#: Errors that, several times in a row, mean it is no use asking further.
_GIVE_UP_ON = ("SourceUnavailableError", "RateLimitedError")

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
    workers: int = MAX_PARALLEL,
    rate_limit_wait: float = RATE_LIMIT_WAIT_SECONDS,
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
    :param pause: Seconds each request waits before it is sent (not the first).
    :param give_up_after: Stop contacting the source after this many
        ``SourceUnavailableError`` or ``RateLimitedError`` results in a row; the remaining
        instruments
        are reported as skipped. ``None`` always tries every instrument.
    :param sleep: Function used to wait; tests pass a stub.
    :param workers: How many instruments to fetch at the same time.
    :param rate_limit_wait: Seconds to wait after the source said there are too many
        requests, before going on one at a time.
    :param cancel: Asked before each instrument; when it returns ``True`` the load
        stops there. What was stored stays, and the report says ``cancelled``.
    :returns: A :class:`LoadReport` listing successes and failures.
    """
    return _run(
        source, repo, instruments, lambda last: start, end, progress, pause, sleep, give_up_after,
        cancel=cancel, workers=workers, rate_limit_wait=rate_limit_wait,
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
    workers: int = MAX_PARALLEL,
    rate_limit_wait: float = RATE_LIMIT_WAIT_SECONDS,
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
    :param pause: Seconds each request waits before it is sent (not the first).
    :param give_up_after: Stop contacting the source after this many
        ``SourceUnavailableError`` or ``RateLimitedError`` results in a row; the remaining
        instruments
        are reported as skipped. ``None`` always tries every instrument.
    :param sleep: Function used to wait; tests pass a stub.
    :param workers: How many instruments to fetch at the same time.
    :param rate_limit_wait: Seconds to wait after the source said there are too many
        requests, before going on one at a time.
    :param cancel: Asked before each instrument; when it returns ``True`` the update
        stops there. What was stored stays, and the report says ``cancelled``.
    :returns: A :class:`LoadReport`; ``new_rows`` counts days not stored before.
    """
    def start_for(last: date | None) -> date:
        return EARLIEST_DATE if last is None else last - timedelta(days=OVERLAP_DAYS)

    return _run(
        source, repo, instruments, start_for, end, progress, pause, sleep, give_up_after,
        detect_restatement=True, cancel=cancel, workers=workers,
        rate_limit_wait=rate_limit_wait,
    )


@dataclass
class _Job:
    """One instrument being downloaded.

    :param position: Its place in the list that was asked for.
    :param symbol: Its ticker.
    :param last: Its last stored day, or ``None``.
    :param start: First day to ask for.
    :param reload: Whether the whole history is being fetched again after a restatement.
    :param retried: Whether it was refused once for too many requests.
    """

    position: int
    symbol: str
    last: date | None = None
    start: date | None = None
    reload: bool = False
    retried: bool = False


class _Download:
    """One run over a list of instruments; see :func:`_run` for the settings."""

    def __init__(
        self, source, repo, instruments, start_for, end, progress, pause, sleep,
        give_up_after, detect_restatement, cancel, workers, rate_limit_wait,
    ) -> None:
        """Keep the settings and start with everything waiting."""
        self.source, self.repo, self.end = source, repo, end
        self.start_for, self.progress = start_for, progress
        self.pause, self.sleep, self.give_up_after = pause, sleep, give_up_after
        self.detect_restatement, self.cancel = detect_restatement, cancel
        self.limit, self.rate_limit_wait = max(1, workers), rate_limit_wait
        self.total = len(instruments)
        self.waiting = deque(_Job(n, item.symbol) for n, item in enumerate(instruments))
        #: Jobs to try once more, before any that have not started.
        self.again: deque[_Job] = deque()
        self.running: dict[Future, _Job] = {}
        self.results: dict[int, InstrumentResult] = {}
        self.failed_in_a_row = 0
        self.last_failure = ""
        self.must_wait = False
        self.requested = False
        self.cancelled = False

    def run(self) -> LoadReport:
        """Download everything, or up to where the user stopped it."""
        pool = ThreadPoolExecutor(self.limit, thread_name_prefix="download")
        try:
            while True:
                self._start_jobs(pool)
                if not self.running:
                    break
                done, _ = wait(self.running, return_when=FIRST_COMPLETED)
                for future in sorted(done, key=lambda f: self.running[f].position):
                    self._handle(pool, self.running.pop(future), future)
        finally:
            pool.shutdown(cancel_futures=True)
        if self.cancelled:
            log.info("Load cancelled after %d of %d instruments", len(self.results), self.total)
        return LoadReport(tuple(self.results[n] for n in sorted(self.results)), self.cancelled)

    def _stop_asked(self) -> bool:
        """Ask whether to stop, and remember that work was left undone."""
        if self.cancel and self.cancel():
            self.cancelled = True
        return self.cancelled

    def _start_jobs(self, pool: ThreadPoolExecutor) -> None:
        """Start as many waiting jobs as there is room for."""
        while (self.again or self.waiting) and len(self.running) < self.limit:
            if self._stop_asked():
                return
            if self.must_wait:
                if self.running:
                    return
                self._wait_out_the_limit()
                continue
            if self.again:
                job = self.again.popleft()
                if not self._skip(job):
                    self._submit(pool, job)
            else:
                self._begin(pool, self.waiting.popleft())

    def _skip(self, job: _Job) -> bool:
        """Record an instrument as skipped if it is no use asking any more.

        :returns: Whether it was skipped.
        """
        if not self.give_up_after or self.failed_in_a_row < self.give_up_after:
            return False
        reason = ("too many requests" if self.last_failure == "RateLimitedError"
                  else "data source unavailable")
        self._record(job, InstrumentResult(
            job.symbol, error=f"{self.last_failure}: skipped, {reason}",
            error_type=self.last_failure), attempted=False)
        return True

    def _begin(self, pool: ThreadPoolExecutor, job: _Job) -> None:
        """Work out what to ask for an instrument, and ask unless there is no need."""
        if self.progress:
            self.progress(len(self.results), self.total, job.symbol, None)
        if self._skip(job):
            return
        job.last = self.repo.get_last_date(job.symbol)
        job.start = self.start_for(job.last)
        if job.start > self.end or (
                self.detect_restatement and job.last is not None and job.last > self.end):
            self._store(job, [])
            return
        self._submit(pool, job)

    def _submit(self, pool: ThreadPoolExecutor, job: _Job) -> None:
        """Send one request from another thread."""
        delay = self.pause if self.requested else 0
        self.requested = True
        start = EARLIEST_DATE if job.reload else job.start
        self.running[pool.submit(self._fetch, job.symbol, start, delay)] = job

    def _fetch(self, symbol: str, start: date, delay: float) -> list[PriceRow]:
        """Wait, then fetch; runs in a thread of the pool and touches no data."""
        if delay:
            self.sleep(delay)
        return self.source.fetch_daily(symbol, start, self.end)

    def _handle(self, pool: ThreadPoolExecutor, job: _Job, future: Future) -> None:
        """Store what a request gave, or decide what to do about its error."""
        try:
            try:
                rows = future.result()
            except EmptyResultError:
                if job.last is None or job.reload:
                    raise
                rows = []  # nothing new since the last stored day
        except RateLimitedError as exc:
            if job.retried:
                self._fail(job, exc)
                return
            log.warning("%s: %s; waiting and trying once more", job.symbol, exc)
            job.retried = True
            self.again.append(job)
            self.limit, self.must_wait = 1, True
        except DataSourceError as exc:
            self._fail(job, exc)
        else:
            if (self.detect_restatement and not job.reload and job.last is not None
                    and _is_restated(self.repo, job.symbol, job.start, job.last, rows)):
                if self._stop_asked():
                    return  # storing only the new days would hide the restatement
                log.info("%s: history was restated (split or dividend); reloading it",
                         job.symbol)
                job.reload = True
                self._submit(pool, job)
                return
            self._store(job, rows)

    def _store(self, job: _Job, rows: list[PriceRow]) -> None:
        """Save the prices of an instrument and count it as done."""
        self.repo.upsert_prices(rows)
        new = sum(1 for r in rows if job.last is None or r.date > job.last)
        log.info("%s: fetched %d rows, %d new", job.symbol, len(rows), new)
        self._record(job, InstrumentResult(
            job.symbol, rows=len(rows), new_rows=new, restated=job.reload))

    def _fail(self, job: _Job, exc: DataSourceError) -> None:
        """Count an instrument as done with an error."""
        result = InstrumentResult(
            job.symbol, error=f"{type(exc).__name__}: {exc}", error_type=type(exc).__name__)
        log.warning("%s: %s", job.symbol, result.error)
        self._record(job, result)

    def _record(self, job: _Job, result: InstrumentResult, attempted: bool = True) -> None:
        """Keep a result and report the progress.

        :param attempted: ``False`` for an instrument that was skipped.
        """
        if attempted:
            if result.error_type in _GIVE_UP_ON:
                self.failed_in_a_row += 1
                self.last_failure = result.error_type
            else:
                self.failed_in_a_row = 0
        self.results[job.position] = result
        if self.progress:
            self.progress(len(self.results), self.total, job.symbol, result)

    def _wait_out_the_limit(self) -> None:
        """Wait before asking again, looking now and then whether to stop."""
        log.info("Too many requests; waiting %.0f seconds", self.rate_limit_wait)
        left = self.rate_limit_wait
        while left > 0 and not self._stop_asked():
            self.sleep(min(_WAIT_STEP_SECONDS, left))
            left -= _WAIT_STEP_SECONDS
        self.must_wait = False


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
    workers: int = MAX_PARALLEL,
    rate_limit_wait: float = RATE_LIMIT_WAIT_SECONDS,
) -> LoadReport:
    """Fetch and store each instrument, collecting per-instrument results.

    :param start_for: Maps an instrument's last stored date (``None`` if it
        has none) to the first day to request.
    :param detect_restatement: Compare re-fetched older days with the stored
        ones and reload the whole history when they differ.
    :param cancel: Asked before each instrument; ``True`` stops the run.
    """
    repo.upsert_instruments(instruments)
    return _Download(
        source, repo, instruments, start_for, end or date.today(), progress, pause, sleep,
        give_up_after, detect_restatement, cancel, workers, rate_limit_wait,
    ).run()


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
        help="also the optional indexes and their stocks (several thousand instruments)")
    parser.add_argument("--instruments", type=Path, help="CSV file (default: bundled list)")
    args = parser.parse_args(argv)
    log_path = configure_logging(args.log_level)

    repo = PriceRepository.at_path(args.db) if args.db else PriceRepository()
    instruments = load_instruments(args.instruments)
    if not (args.all or args.instruments):
        instruments = core_instruments(instruments)

    def show(done: int, total: int, symbol: str, result: InstrumentResult | None) -> None:
        if result is None:
            return  # several are fetched at once, so a line is printed when one is done
        outcome = (f"{result.rows} days ({result.new_rows} new)" if result.ok
                   else f"FAILED ({result.error})")
        print(f"[{done}/{total}] {symbol} ... {outcome}", flush=True)

    run = update_history if args.update else load_history
    report = run(YahooDataSource(), repo, instruments, progress=show)
    repo.close()
    print(format_report(report))
    print(f"Log file: {log_path}")
    return 1 if report.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
