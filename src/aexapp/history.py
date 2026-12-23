"""Initial history load: download the full daily history of every instrument.

The loader ties the three parts together: the instrument list, a
:class:`~aexapp.datasource.DataSource` and the
:class:`~aexapp.repository.PriceRepository`. Each instrument is fetched once,
with one request covering all available history. A failure on one instrument
is recorded and the others still run.

Run it from the command line with ``python -m aexapp.history``.
"""

from __future__ import annotations

import argparse
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from aexapp.datasource import DataSource, DataSourceError, YahooDataSource
from aexapp.instruments import load_instruments
from aexapp.repository import Instrument, PriceRepository

#: Start date used to ask for "everything"; providers return what they have.
EARLIEST_DATE = date(1980, 1, 1)

#: Pause between requests, to stay friendly to Yahoo's rate limits.
DEFAULT_PAUSE_SECONDS = 0.25


@dataclass(frozen=True)
class InstrumentResult:
    """Outcome of loading one instrument.

    :param symbol: The instrument's ticker.
    :param rows: Number of daily rows stored (0 on failure).
    :param error: ``None`` on success, otherwise a short message such as
        ``"EmptyResultError: no prices"``.
    """

    symbol: str
    rows: int = 0
    error: str | None = None

    @property
    def ok(self) -> bool:
        """Whether the instrument was loaded without error."""
        return self.error is None


@dataclass(frozen=True)
class LoadReport:
    """Summary of a whole load.

    :param results: One result per instrument, in the order they were loaded.
    """

    results: tuple[InstrumentResult, ...]

    @property
    def succeeded(self) -> list[InstrumentResult]:
        """Results of the instruments that loaded."""
        return [r for r in self.results if r.ok]

    @property
    def failed(self) -> list[InstrumentResult]:
        """Results of the instruments that failed."""
        return [r for r in self.results if not r.ok]

    @property
    def total_rows(self) -> int:
        """Total number of daily rows stored."""
        return sum(r.rows for r in self.results)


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
    :param sleep: Function used to wait; tests pass a stub.
    :returns: A :class:`LoadReport` listing successes and failures.
    """
    end = end or date.today()
    total = len(instruments)
    repo.upsert_instruments(instruments)
    results: list[InstrumentResult] = []
    for done, instrument in enumerate(instruments):
        symbol = instrument.symbol
        if progress:
            progress(done, total, symbol, None)
        if done and pause:
            sleep(pause)
        try:
            rows = source.fetch_daily(symbol, start, end)
            repo.upsert_prices(rows)
            result = InstrumentResult(symbol, rows=len(rows))
        except DataSourceError as exc:
            result = InstrumentResult(symbol, error=f"{type(exc).__name__}: {exc}")
        results.append(result)
        if progress:
            progress(done + 1, total, symbol, result)
    return LoadReport(tuple(results))


def format_report(report: LoadReport) -> str:
    """Render a report as text, listing every failure.

    :param report: The report to describe.
    :returns: A multi-line summary.
    """
    lines = [
        f"Loaded {len(report.succeeded)} of {len(report.results)} instruments, "
        f"{report.total_rows} daily rows."
    ]
    if report.failed:
        lines.append(f"{len(report.failed)} failed:")
        lines.extend(f"  {r.symbol}: {r.error}" for r in report.failed)
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """Command line entry point: load all history into the database.

    :param argv: Arguments; defaults to ``sys.argv[1:]``.
    :returns: Exit code: 0 when everything loaded, 1 when any instrument failed.
    """
    parser = argparse.ArgumentParser(
        prog="python -m aexapp.history",
        description="Download the full daily history of every instrument.",
    )
    parser.add_argument("--db", type=Path, help="SQLite file (default: per-user data folder)")
    parser.add_argument("--instruments", type=Path, help="CSV file (default: bundled list)")
    args = parser.parse_args(argv)

    repo = PriceRepository.at_path(args.db) if args.db else PriceRepository()
    instruments = load_instruments(args.instruments)

    def show(done: int, total: int, symbol: str, result: InstrumentResult | None) -> None:
        if result is None:
            print(f"[{done + 1}/{total}] {symbol} ...", end=" ", flush=True)
        elif result.ok:
            print(f"{result.rows} days")
        else:
            print(f"FAILED ({result.error})")

    report = load_history(YahooDataSource(), repo, instruments, progress=show)
    repo.close()
    print(format_report(report))
    return 1 if report.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
