"""Watchlist data: last close and daily change per instrument.

Pure Python, no Qt: the table in :mod:`aexapp.ui.watchlist_model` only displays
what this module computes, and all data comes through the repository.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta

from aexapp.chartdata import REFERENCE_SYMBOL
from aexapp.crossover import Crossover, find_crossovers, recent_crossover
from aexapp.pricecontext import price_context
from aexapp.relative import PERIODS, RelativePerformance, relative_performance
from aexapp.repository import Instrument, PriceRepository

#: How many calendar days of closes make the sparkline of a row (about three months).
LOOKBACK_DAYS = 90

#: How many calendar days of closes to load: enough for the 252 trading days of the
#: 52-week range (about 365 calendar days) with room for holidays, and for the 200 closes
#: the Golden/Death Cross needs plus the recent days.
LOAD_DAYS = 400


@dataclass(frozen=True)
class Benchmark:
    """The index a stock is compared with.

    :param symbol: The index's ticker.
    :param label: What it is called, such as ``"AEX"``.
    """

    symbol: str
    label: str


#: The benchmark of a stock that the instrument list says nothing about.
DEFAULT_BENCHMARK = Benchmark(REFERENCE_SYMBOL, "AEX")


@dataclass(frozen=True)
class WatchlistEntry:
    """One row of the watchlist.

    :param symbol: Ticker.
    :param name: Display name.
    :param last_close: Latest stored close, or ``None`` if nothing is stored.
    :param change_pct: Change versus the previous close in percent, or ``None``
        if there is no previous close.
    :param as_of: Date of ``last_close``, or ``None``.
    :param trend: Recent closes, oldest first, for the sparkline (empty if none).
    :param high_52w: Highest close of the last 252 trading days, or ``None`` if there is
        too little data (see :func:`aexapp.pricecontext.price_context`).
    :param low_52w: Lowest close of the same period, or ``None``.
    :param drawdown_pct: How far ``last_close`` is below ``high_52w`` in percent, or ``None``.
    :param relative: How the stock did against its index over each period of
        :data:`aexapp.relative.PERIODS`; a period is missing when there is not enough
        history, and an index itself has none.
    :param crossover: The Golden or Death Cross of the last few trading days
        (:data:`aexapp.crossover.RECENT_DAYS`), or ``None``.
    :param crossover_age: How many trading days before ``as_of`` that crossing was.
    :param benchmark: Name of the index ``relative`` compares with; empty for an index.
    :param benchmark_symbol: Ticker of that index; empty for an index.
    :param currency: What the prices are quoted in, such as ``EUR``.
    """

    symbol: str
    name: str
    last_close: float | None
    change_pct: float | None
    as_of: date | None
    trend: tuple[float, ...] = ()
    high_52w: float | None = None
    low_52w: float | None = None
    drawdown_pct: float | None = None
    relative: dict[str, RelativePerformance] = field(default_factory=dict)
    crossover: Crossover | None = None
    crossover_age: int = 0
    benchmark: str = DEFAULT_BENCHMARK.label
    benchmark_symbol: str = DEFAULT_BENCHMARK.symbol
    currency: str = "EUR"


def build_watchlist(
    repo: PriceRepository,
    symbols: Sequence[str] | None = None,
    benchmarks: Mapping[str, Benchmark] | None = None,
) -> list[WatchlistEntry]:
    """Compute the watchlist from stored prices.

    :param repo: Where prices are stored.
    :param symbols: Tickers to show, in order; ``None`` shows every stored instrument.
    :returns: One entry per instrument. Instruments without prices are included
        with empty values, so they are visible rather than silently missing.
    :param benchmarks: The index each stock is compared with, from :func:`benchmarks_for`;
        a stock it does not name is compared with :data:`DEFAULT_BENCHMARK`.
    """
    known = {item.symbol: item for item in repo.get_instruments()}
    if symbols is None:
        order = sorted(known, key=lambda s: (known[s].type != "index", known[s].name))
    else:
        order = [s for s in symbols if s in known]
    latest = repo.get_latest_date()
    start = latest - timedelta(days=LOAD_DAYS) if latest else None
    rows_by_symbol: dict[str, list] = {s: [] for s in order}
    chosen = benchmarks or {}
    against = {s: chosen.get(s, DEFAULT_BENCHMARK) for s in order if known[s].type != "index"}
    references: dict[str, dict[date, float]] = {b.symbol: {} for b in against.values()}
    for row in repo.get_prices(list({*order, *references}), start=start):
        if row.symbol in references:
            references[row.symbol][row.date] = row.close
        if row.symbol in rows_by_symbol:
            rows_by_symbol[row.symbol].append(row)
    trend_start = latest - timedelta(days=LOOKBACK_DAYS) if latest else None
    return [
        _entry(known[s], rows_by_symbol[s], trend_start, against.get(s),
               references[against[s].symbol] if s in against else {})
        for s in order
    ]


def index_label(index: Instrument) -> str:
    """Return the name of an index without the word "Index" ("AEX").

    :param index: An instrument of type ``index``.
    """
    return index.name.removesuffix(" Index")


def _memberships(instrument: Instrument, indexes: Sequence[Instrument]) -> tuple[str, ...]:
    """Return the indexes a stock is part of; the first index when the list names none."""
    return instrument.member_of or tuple(i.symbol for i in indexes[:1])


def index_members(instruments: Sequence[Instrument]) -> list[tuple[str, list[str]]]:
    """List the indexes that can be looked at, each with what its overview shows.

    Every index of the instrument list is offered, labelled by :func:`index_label`. Its
    overview shows the index itself and then its stocks by name, as the list's
    ``member_of`` column says.

    :param instruments: The instrument list.
    :returns: ``(label, symbols)`` per index; indexes of one region are kept together, the
        regions and the indexes within them in list order.
    """
    indexes = [i for i in instruments if i.type == "index"]
    regions = list(dict.fromkeys(i.region for i in indexes))
    stocks = sorted((i for i in instruments if i.type != "index"), key=lambda i: i.name.lower())
    return [
        (index_label(index),
         [index.symbol,
          *(s.symbol for s in stocks if index.symbol in _memberships(s, indexes))])
        for index in sorted(indexes, key=lambda i: regions.index(i.region))
    ]


def benchmarks_for(
    instruments: Sequence[Instrument], index_symbol: str | None = None
) -> dict[str, Benchmark]:
    """Say which index each stock is compared with.

    :param instruments: The instrument list.
    :param index_symbol: The index being looked at; its stocks are compared with it even
        when they are part of another index too.
    :returns: The benchmark by stock ticker: by default the first index the stock is
        part of.
    """
    indexes = [i for i in instruments if i.type == "index"]
    by_symbol = {i.symbol: Benchmark(i.symbol, index_label(i)) for i in indexes}
    result: dict[str, Benchmark] = {}
    for stock in instruments:
        member_of = _memberships(stock, indexes)
        if stock.type == "index" or not member_of:
            continue
        result[stock.symbol] = by_symbol[
            index_symbol if index_symbol in member_of else member_of[0]]
    return result


def list_choices(repo: PriceRepository) -> list[tuple[str, str]]:
    """List every instrument the user can put on the watchlist.

    :param repo: Where instruments are stored.
    :returns: ``(symbol, name)`` pairs, the index first, then stocks by name.
    """
    items = sorted(repo.get_instruments(), key=lambda i: (i.type != "index", i.name.lower()))
    return [(item.symbol, item.name) for item in items]


def _entry(
    item: Instrument,
    rows: list,
    trend_start: date | None,
    benchmark: Benchmark | None,
    reference: dict[date, float],
) -> WatchlistEntry:
    """Build one entry from an instrument's rows (oldest first).

    :param trend_start: First day of the sparkline; the range uses all the rows.
    :param benchmark: The index to compare with; ``None`` for an index itself.
    :param reference: That index's closes by day.
    """
    named, against = (benchmark.label, benchmark.symbol) if benchmark else ("", "")
    if not rows:
        return WatchlistEntry(item.symbol, item.name, None, None, None,
                              benchmark=named, benchmark_symbol=against,
                              currency=item.currency)
    last = rows[-1]
    change = None
    if len(rows) > 1 and rows[-2].close:
        change = (last.close / rows[-2].close - 1) * 100
    trend = tuple(
        r.close for r in rows
        if r.close is not None and (trend_start is None or r.date >= trend_start)
    )
    context = price_context([r.close for r in rows])
    relative: dict[str, RelativePerformance] = {}
    if benchmark:
        closes = {r.date: r.close for r in rows if r.close is not None}
        for label in PERIODS:
            found = relative_performance(closes, reference, label)
            if found is not None:
                relative[label] = found
    priced = [r for r in rows if r.close is not None]
    cross = recent_crossover(
        find_crossovers([r.date for r in priced], [r.close for r in priced]), len(priced))
    return WatchlistEntry(
        item.symbol, item.name, last.close, change, last.date, trend,
        *((context.high, context.low, context.drawdown_pct) if context else (None, None, None)),
        relative, cross, 0 if cross is None else len(priced) - 1 - cross.index,
        named, against, item.currency,
    )
