"""Data verification: is every instrument available, and are the prices right?

Three checks, all usable from the command line (``python -m aexapp.checks``):

- :func:`check_coverage` asks the data source for the history of every
  instrument and lists the ones that are missing, plus days on which a stock
  has no price although the index traded.
- :func:`compare_closes` compares stored closing prices with reference values
  (for example copied from live.euronext.com) and lists the differences.
- :func:`latest_closes` lists the newest stored closes, so you can read them
  next to the values on live.euronext.com (``latest`` command). Add ``--stored``
  to ``compare`` to compare what is stored, which is what the app shows, instead
  of fetching fresh values from Yahoo.
"""

from __future__ import annotations

import argparse
import csv
import logging
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from aexapp.datasource import DataSource, DataSourceError, YahooDataSource
from aexapp.instruments import load_instruments
from aexapp.logsetup import configure_logging
from aexapp.repository import Instrument, PriceRepository, PriceRow

log = logging.getLogger(__name__)

#: How far back the coverage check looks by default.
DEFAULT_YEARS = 5
#: A last price older than this many days counts as stale.
STALE_AFTER_DAYS = 7
#: How many of the newest stored days the ``latest`` command lists per instrument.
DEFAULT_LATEST_DAYS = 5
#: Prices differing by at most this much (in currency units) count as equal.
DEFAULT_TOLERANCE = 0.005


@dataclass(frozen=True)
class InstrumentCoverage:
    """Coverage of one instrument.

    :param symbol: The ticker.
    :param rows: Number of daily rows returned for the checked period.
    :param first: First day returned, if any.
    :param last: Last day returned, if any.
    :param error: Problem description, or ``None`` when prices were returned.
    :param missing_days: Trading days in the period (days most instruments have a
        price) on which this instrument has none, from its own first day on (so days at
        the end that it lags behind the others count too).
    """

    symbol: str
    rows: int = 0
    first: date | None = None
    last: date | None = None
    error: str | None = None
    missing_days: tuple[date, ...] = ()

    @property
    def ok(self) -> bool:
        """Whether prices were returned."""
        return self.error is None

    def stale(self, today: date) -> bool:
        """Whether the last price is older than :data:`STALE_AFTER_DAYS` days."""
        return self.last is not None and (today - self.last).days > STALE_AFTER_DAYS


@dataclass(frozen=True)
class CoverageReport:
    """Result of :func:`check_coverage`.

    :param start: First day asked for.
    :param end: Last day asked for.
    :param items: One entry per instrument, in the order checked.
    """

    start: date
    end: date
    items: tuple[InstrumentCoverage, ...] = field(default_factory=tuple)

    @property
    def missing(self) -> list[InstrumentCoverage]:
        """Instruments for which the source returned no prices (missing or wrong tickers)."""
        return [i for i in self.items if not i.ok]

    @property
    def stale(self) -> list[InstrumentCoverage]:
        """Instruments whose newest price is old."""
        return [i for i in self.items if i.ok and i.stale(self.end)]

    @property
    def with_gaps(self) -> list[InstrumentCoverage]:
        """Instruments with trading days missing."""
        return [i for i in self.items if i.missing_days]


def check_coverage(
    source: DataSource,
    instruments: Sequence[Instrument],
    *,
    start: date | None = None,
    end: date | None = None,
    pause: float = 0.25,
    sleep: Callable[[float], None] | None = None,
) -> CoverageReport:
    """Fetch every instrument and report what is missing.

    A day counts as a trading day of an index when at least half of the index and its
    stocks that returned prices have one. An instrument "misses" a day when it is a
    trading day but the instrument has no price, from the instrument's own
    first returned day on. This also finds gaps in the index itself.

    :param source: Where prices come from.
    :param instruments: Instruments to check; the indexes are moved to the front.
    :param start: First day to ask for; defaults to :data:`DEFAULT_YEARS` years back.
    :param end: Last day to ask for; defaults to today.
    :param pause: Seconds between requests.
    :param sleep: Function used to wait; defaults to ``time.sleep``.
    :returns: The :class:`CoverageReport`.
    """
    sleep = sleep or time.sleep
    end = end or date.today()
    start = start or end - timedelta(days=365 * DEFAULT_YEARS)
    ordered = sorted(instruments, key=lambda i: i.type != "index")
    first_index = ordered[0].symbol if ordered else ""
    # Exchanges have their own holidays, so trading days are counted per index.
    groups = {
        i.symbol: i.symbol if i.type == "index" else next(iter(i.member_of), first_index)
        for i in ordered
    }

    fetched: dict[str, list[PriceRow] | str] = {}
    for n, instrument in enumerate(ordered):
        if n and pause:
            sleep(pause)
        try:
            fetched[instrument.symbol] = source.fetch_daily(instrument.symbol, start, end)
        except DataSourceError as exc:
            log.warning("%s: %s: %s", instrument.symbol, type(exc).__name__, exc)
            fetched[instrument.symbol] = f"{type(exc).__name__}: {exc}"

    day_sets = {s: {r.date for r in v} for s, v in fetched.items() if isinstance(v, list)}
    trading_days = {
        group: _majority_days([day_sets[s] for s in day_sets if groups[s] == group])
        for group in set(groups.values())
    }
    items = []
    for instrument in ordered:
        result = fetched[instrument.symbol]
        if isinstance(result, str):
            items.append(InstrumentCoverage(instrument.symbol, error=result))
            continue
        days = {r.date for r in result}
        first, last = min(days), max(days)
        missing = tuple(sorted(
            d for d in trading_days[groups[instrument.symbol]] if d >= first and d not in days))
        items.append(InstrumentCoverage(instrument.symbol, len(result), first, last, None, missing))
    return CoverageReport(start, end, tuple(items))


def _majority_days(day_sets: list[set[date]]) -> set[date]:
    """Return the days that at least half of the instruments have a price for."""
    counts: dict[date, int] = {}
    for days in day_sets:
        for day in days:
            counts[day] = counts.get(day, 0) + 1
    return {d for d, n in counts.items() if n * 2 >= len(day_sets)}


def format_coverage(report: CoverageReport) -> str:
    """Render a coverage report as text, listing missing tickers first.

    :param report: The report to describe.
    :returns: A multi-line summary.
    """
    found = len(report.items) - len(report.missing)
    lines = [
        f"Coverage {report.start} to {report.end}: "
        f"{found} of {len(report.items)} instruments have prices.",
        "",
        f"{'symbol':10} {'rows':>6}  {'first':10}  {'last':10}  {'days missing':>21}",
    ]
    for i in report.items:
        if i.ok:
            lines.append(
                f"{i.symbol:10} {i.rows:6}  {i.first}  {i.last}  {len(i.missing_days):21}"
            )
        else:
            lines.append(f"{i.symbol:10} {'-':>6}  MISSING: {i.error}")
    if report.missing:
        lines += ["", "Missing or wrong tickers:"] + [f"  {i.symbol}" for i in report.missing]
    else:
        lines += ["", "Missing or wrong tickers: none"]
    if report.stale:
        lines += ["", "Stale (last price older than a week):"]
        lines += [f"  {i.symbol}: last price {i.last}" for i in report.stale]
    if report.with_gaps:
        lines += ["", "Days with no price although most instruments traded (first 5 shown):"]
        for i in report.with_gaps:
            shown = ", ".join(d.isoformat() for d in i.missing_days[:5])
            lines.append(f"  {i.symbol}: {len(i.missing_days)} ({shown})")
    return "\n".join(lines)


@dataclass(frozen=True)
class CloseComparison:
    """One reference closing price compared with the stored one.

    :param symbol: The ticker.
    :param day: The trading day.
    :param expected: The reference close (for example from Euronext).
    :param actual: Our close, or ``None`` when we have no price for that day.
    :param tolerance: Largest accepted absolute difference.
    """

    symbol: str
    day: date
    expected: float
    actual: float | None
    tolerance: float

    @property
    def difference(self) -> float | None:
        """``actual - expected``, or ``None`` when we have no price."""
        return None if self.actual is None else self.actual - self.expected

    @property
    def ok(self) -> bool:
        """Whether we have the price and it is within the tolerance."""
        return self.difference is not None and abs(self.difference) <= self.tolerance


def load_reference_closes(path: Path) -> list[tuple[str, date, float]]:
    """Read reference closes from a CSV file.

    The file needs the header ``symbol,date,close`` with ISO dates (``2026-12-23``)
    and a dot as the decimal mark. A comma decimal mark is accepted too.

    :param path: CSV file.
    :returns: ``(symbol, day, close)`` tuples.
    :raises ValueError: If the header or a value is invalid.
    """
    with Path(path).open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None or [f.strip() for f in reader.fieldnames] != [
            "symbol", "date", "close",
        ]:
            raise ValueError(f"{path}: header must be symbol,date,close")
        rows = []
        for number, record in enumerate(reader, start=2):
            try:
                rows.append(
                    (
                        record["symbol"].strip(),
                        date.fromisoformat(record["date"].strip()),
                        float(record["close"].strip().replace(",", ".")),
                    )
                )
            except (ValueError, AttributeError) as exc:
                raise ValueError(f"{path}, line {number}: {exc}") from exc
    return rows


def compare_closes(
    prices: Sequence[PriceRow],
    reference: Sequence[tuple[str, date, float]],
    tolerance: float = DEFAULT_TOLERANCE,
) -> list[CloseComparison]:
    """Compare stored closes with reference closes.

    :param prices: Rows we hold (any instruments and days).
    :param reference: ``(symbol, day, close)`` values to check against.
    :param tolerance: Largest accepted absolute difference.
    :returns: One comparison per reference value, in the given order.
    """
    ours = {(p.symbol, p.date): p.close for p in prices}
    return [
        CloseComparison(symbol, day, close, ours.get((symbol, day)), tolerance)
        for symbol, day, close in reference
    ]


def format_comparison(results: Sequence[CloseComparison]) -> str:
    """Render comparisons as a table with a verdict.

    :param results: Output of :func:`compare_closes`.
    :returns: A multi-line summary.
    """
    lines = [f"{'symbol':10} {'date':10} {'reference':>11} {'ours':>11} {'difference':>11}  result"]
    for r in results:
        ours = "-" if r.actual is None else f"{r.actual:.4f}"
        diff = "-" if r.difference is None else f"{r.difference:+.4f}"
        verdict = "ok" if r.ok else ("NO PRICE" if r.actual is None else "DIFFERENT")
        lines.append(f"{r.symbol:10} {r.day} {r.expected:11.4f} {ours:>11} {diff:>11}  {verdict}")
    bad = [r for r in results if not r.ok]
    lines.append("")
    lines.append(
        f"{len(results) - len(bad)} of {len(results)} closes match within "
        f"{results[0].tolerance if results else DEFAULT_TOLERANCE}."
    )
    return "\n".join(lines)


def latest_closes(
    repo: PriceRepository, symbols: Sequence[str] | None = None, days: int = DEFAULT_LATEST_DAYS
) -> list[tuple[Instrument, list[PriceRow]]]:
    """Collect the newest stored closes of each instrument.

    :param repo: Where prices are stored.
    :param symbols: Tickers to include; ``None`` means every stored instrument.
    :param days: How many of the newest stored days to return per instrument.
    :returns: ``(instrument, rows)`` pairs, the index first and then the stocks by name.
        ``rows`` are newest first and empty when nothing is stored.
    """
    known = sorted(repo.get_instruments(), key=lambda i: (i.type != "index", i.name.lower()))
    chosen = [i for i in known if symbols is None or i.symbol in symbols]
    out = []
    for item in chosen:
        last = repo.get_last_date(item.symbol)
        start = None if last is None else last - timedelta(days=days * 3 + 10)
        rows = repo.get_prices([item.symbol], start=start)
        out.append((item, sorted(rows, key=lambda r: r.date, reverse=True)[:days]))
    return out


def format_latest(entries: Sequence[tuple[Instrument, list[PriceRow]]]) -> str:
    """Render the newest stored closes as a table to compare with Euronext.

    :param entries: Output of :func:`latest_closes`.
    :returns: A multi-line table with a reminder about the newest day.
    """
    lines = [f"{'symbol':10} {'name':22} {'date':10} {'close':>12}"]
    for item, rows in entries:
        if not rows:
            lines.append(f"{item.symbol:10} {item.name[:22]:22} {'no data':10} {'-':>12}")
        for row in rows:
            lines.append(f"{item.symbol:10} {item.name[:22]:22} {row.date} {row.close:12.4f}")
    lines.append("")
    lines.append(
        "The newest day can be provisional until the market has closed and the app has "
        "updated again; compare days that are at least one trading day old."
    )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """Command line entry point.

    ``coverage`` fetches every instrument and lists what is missing.
    ``compare`` fetches the instruments in a reference file and compares closes
    (``--stored`` compares the stored closes instead of fetching them).
    ``latest`` prints the newest stored closes.

    :param argv: Arguments; defaults to ``sys.argv[1:]``.
    :returns: Exit code: 0 when everything is found/matches, 1 otherwise.
    """
    parser = argparse.ArgumentParser(prog="python -m aexapp.checks", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    cov = sub.add_parser("coverage", help="check that every instrument returns prices")
    cov.add_argument("--years", type=int, default=DEFAULT_YEARS, help="period to check")
    cov.add_argument("--instruments", type=Path, help="CSV file (default: bundled list)")
    cmp_ = sub.add_parser("compare", help="compare closes with a reference CSV")
    cmp_.add_argument("reference", type=Path, help="CSV with header symbol,date,close")
    cmp_.add_argument("--tolerance", type=float, default=DEFAULT_TOLERANCE)
    cmp_.add_argument(
        "--stored", action="store_true", help="compare the stored closes instead of fetching"
    )
    cmp_.add_argument("--db", type=Path, help="SQLite file for --stored (default: the app's)")
    lat = sub.add_parser("latest", help="print the newest stored closes")
    lat.add_argument("--days", type=int, default=DEFAULT_LATEST_DAYS, help="days per instrument")
    lat.add_argument("--symbols", nargs="+", help="tickers to show (default: all)")
    lat.add_argument("--db", type=Path, help="SQLite file (default: the app's)")
    args = parser.parse_args(argv)
    configure_logging()

    if args.command == "latest":
        repo = PriceRepository.at_path(args.db) if args.db else PriceRepository()
        try:
            print(format_latest(latest_closes(repo, args.symbols, args.days)))
        finally:
            repo.close()
        return 0

    source = YahooDataSource()

    if args.command == "coverage":
        today = date.today()
        report = check_coverage(
            source,
            load_instruments(args.instruments),
            start=today - timedelta(days=365 * args.years),
            end=today,
        )
        print(format_coverage(report))
        return 1 if report.missing else 0

    reference = load_reference_closes(args.reference)
    days = [d for _, d, _ in reference]
    symbols = sorted({s for s, _, _ in reference})
    prices: list[PriceRow] = []
    if args.stored:
        repo = PriceRepository.at_path(args.db) if args.db else PriceRepository()
        try:
            prices = repo.get_prices(symbols, min(days), max(days))
        finally:
            repo.close()
    else:
        for symbol in symbols:
            try:
                prices += source.fetch_daily(symbol, min(days), max(days))
            except DataSourceError as exc:
                print(f"{symbol}: {type(exc).__name__}: {exc}")
    results = compare_closes(prices, reference, args.tolerance)
    print(format_comparison(results))
    return 0 if results and all(r.ok for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
