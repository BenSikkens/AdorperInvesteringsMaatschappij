"""Where the price stands in its yearly range: 52-week high, low and drawdown.

Pure Python, no Qt and no database: it takes closes and returns numbers.

The range is taken from closing prices, like everything else in the watchlist
(the last close and the daily change), so a stock that closes at a new high has a
drawdown of exactly zero. A year is the last :data:`TRADING_DAYS_52W` rows of stored
data, not 365 calendar days, so holidays and gaps in the data do not shorten it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

#: Trading days in a year, the length of the "52-week" window.
TRADING_DAYS_52W = 252


@dataclass(frozen=True)
class PriceContext:
    """The yearly range of a price and where the last close stands in it.

    :param high: Highest close in the window.
    :param low: Lowest close in the window.
    :param drawdown_pct: How far the last close is below the high, in percent:
        ``(high - last close) / high * 100``. Zero at a new high, never negative.
    :param days: How many closes the window held (less than
        :data:`TRADING_DAYS_52W` for a stock with a short history).
    """

    high: float
    low: float
    drawdown_pct: float
    days: int


def price_context(
    closes: Sequence[float | None], window: int = TRADING_DAYS_52W
) -> PriceContext | None:
    """Work out the 52-week high, low and drawdown from closes.

    :param closes: Daily closes, oldest first. ``None`` values are ignored.
    :param window: How many of the latest closes make up the year.
    :returns: The context, or ``None`` when there are fewer than two closes (a range
        needs a history) or the high is not above zero (no percentage to give).
    """
    recent = [c for c in closes if c is not None][-window:]
    if len(recent) < 2:
        return None
    high, low = max(recent), min(recent)
    if high <= 0:
        return None
    return PriceContext(high, low, (high - recent[-1]) / high * 100, len(recent))
