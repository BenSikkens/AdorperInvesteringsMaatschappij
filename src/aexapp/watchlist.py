"""Watchlist data: last close and daily change per instrument.

Pure Python, no Qt: the table in :mod:`aexapp.ui.watchlist_model` only displays
what this module computes, and all data comes through the repository.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from aexapp.repository import Instrument, PriceRepository

#: How many calendar days of closes to load: covers the previous close over holidays
#: and gives each row a sparkline of about three months.
LOOKBACK_DAYS = 90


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
    """

    symbol: str
    name: str
    last_close: float | None
    change_pct: float | None
    as_of: date | None
    trend: tuple[float, ...] = ()


def build_watchlist(
    repo: PriceRepository, symbols: Sequence[str] | None = None
) -> list[WatchlistEntry]:
    """Compute the watchlist from stored prices.

    :param repo: Where prices are stored.
    :param symbols: Tickers to show, in order; ``None`` shows every stored instrument.
    :returns: One entry per instrument. Instruments without prices are included
        with empty values, so they are visible rather than silently missing.
    """
    known = {item.symbol: item for item in repo.get_instruments()}
    if symbols is None:
        order = sorted(known, key=lambda s: (known[s].type != "index", known[s].name))
    else:
        order = [s for s in symbols if s in known]
    latest = repo.get_latest_date()
    start = latest - timedelta(days=LOOKBACK_DAYS) if latest else None
    rows_by_symbol: dict[str, list] = {s: [] for s in order}
    for row in repo.get_prices(order, start=start):
        rows_by_symbol[row.symbol].append(row)
    return [_entry(known[s], rows_by_symbol[s]) for s in order]


def list_choices(repo: PriceRepository) -> list[tuple[str, str]]:
    """List every instrument the user can put on the watchlist.

    :param repo: Where instruments are stored.
    :returns: ``(symbol, name)`` pairs, the index first, then stocks by name.
    """
    items = sorted(repo.get_instruments(), key=lambda i: (i.type != "index", i.name.lower()))
    return [(item.symbol, item.name) for item in items]


def _entry(item: Instrument, rows: list) -> WatchlistEntry:
    """Build one entry from an instrument's recent rows (oldest first)."""
    if not rows:
        return WatchlistEntry(item.symbol, item.name, None, None, None)
    last = rows[-1]
    change = None
    if len(rows) > 1 and rows[-2].close:
        change = (last.close / rows[-2].close - 1) * 100
    trend = tuple(r.close for r in rows if r.close is not None)
    return WatchlistEntry(item.symbol, item.name, last.close, change, last.date, trend)
