"""Price levels: support and resistance, classic pivot points and Fibonacci retracements.

Plain Python with no Qt and no database, so it can be tested on its own. The functions take
highs, lows and closes (oldest first, ``None`` or ``nan`` where a price is missing) and give
back the prices at which horizontal lines should be drawn. The levels are rules of thumb:
they describe where the price turned or might turn, not where it will.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

#: A swing high (low) is a day whose high (low) is the highest (lowest) of this many days on
#: each side of it, so it is only known this many days later.
SWING_WINDOW = 5
#: Only swings in the last this many days count towards support and resistance.
LOOKBACK = 250
#: Swing prices closer than this fraction of the price are one level.
TOLERANCE = 0.01
#: At most this many support levels and this many resistance levels are kept.
PER_SIDE = 3
#: The retracement ratios of the Fibonacci levels.
FIB_RATIOS = (0.382, 0.5, 0.618)
#: Without a chosen swing, the highest and lowest price of this many latest days are used.
FIB_AUTO_DAYS = 120

SUPPORT = "support"
RESISTANCE = "resistance"


@dataclass(frozen=True)
class Level:
    """One support or resistance level.

    :param kind: :data:`SUPPORT` (below the last close) or :data:`RESISTANCE` (above it).
    :param price: The level, the average of the swing prices that make it up.
    :param touches: How many swing highs and lows are at this level; more is stronger.
    """

    kind: str
    price: float
    touches: int


@dataclass(frozen=True)
class Fibonacci:
    """Fibonacci retracement levels of one swing.

    :param high_index: Index of the day with the swing high.
    :param low_index: Index of the day with the swing low.
    :param high: The swing high.
    :param low: The swing low.
    :param levels: ``(ratio, price)`` for each of :data:`FIB_RATIOS`, in that order.
    """

    high_index: int
    low_index: int
    high: float
    low: float
    levels: tuple[tuple[float, float], ...]


def _finite(value: float | None) -> float | None:
    """Return ``value`` as a float, or ``None`` if it is missing or not finite."""
    if value is None:
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def swing_points(
    highs: Sequence[float | None],
    lows: Sequence[float | None],
    window: int = SWING_WINDOW,
) -> tuple[list[int], list[int]]:
    """Find the swing highs and swing lows.

    A swing high is a day whose high is higher than every high of the ``window`` days before
    it and at least as high as every high of the ``window`` days after it (a swing low is the
    mirror). The first and last ``window`` days cannot be swings, and a window that holds a
    missing price is skipped.

    :param highs: Highest prices, oldest first.
    :param lows: Lowest prices, same length.
    :param window: Days on each side (at least 1).
    :returns: The indices of the swing highs and of the swing lows.
    :raises ValueError: If ``window`` is below 1 or the lists differ in length.
    """
    if window < 1:
        raise ValueError(f"window must be at least 1, not {window}")
    if len(highs) != len(lows):
        raise ValueError("highs and lows must have the same length")
    high = [_finite(v) for v in highs]
    low = [_finite(v) for v in lows]
    top: list[int] = []
    bottom: list[int] = []
    for i in range(window, len(high) - window):
        around_high = high[i - window:i + window + 1]
        around_low = low[i - window:i + window + 1]
        if None in around_high or None in around_low:
            continue
        before, after = around_high[:window], around_high[window + 1:]
        if high[i] > max(before) and high[i] >= max(after):  # type: ignore[operator]
            top.append(i)
        before, after = around_low[:window], around_low[window + 1:]
        if low[i] < min(before) and low[i] <= min(after):  # type: ignore[operator]
            bottom.append(i)
    return top, bottom


def support_resistance(
    highs: Sequence[float | None],
    lows: Sequence[float | None],
    closes: Sequence[float | None],
    window: int = SWING_WINDOW,
    lookback: int = LOOKBACK,
    tolerance: float = TOLERANCE,
    per_side: int = PER_SIDE,
) -> list[Level]:
    """Find support and resistance levels from the recent swing highs and lows.

    The prices of the swings in the last ``lookback`` days are grouped: prices within
    ``tolerance`` of each other become one level at their average. A level below the last
    close is support and one above it is resistance. Only the ``per_side`` nearest of each
    are kept, so the chart does not fill with lines.

    :param highs: Highest prices, oldest first.
    :param lows: Lowest prices, same length.
    :param closes: Closing prices, same length.
    :param window: Days on each side of a swing (see :func:`swing_points`).
    :param lookback: How many of the latest days to look at.
    :param tolerance: How close swing prices must be to count as one level, as a fraction.
    :param per_side: How many levels to keep above and below the last close.
    :returns: The levels, highest price first; empty when there are no swings or no close.
    :raises ValueError: If a number is out of range or the lists differ in length.
    """
    if lookback < 1 or tolerance < 0 or per_side < 1:
        raise ValueError("lookback and per_side must be at least 1 and tolerance not negative")
    if not len(highs) == len(lows) == len(closes):
        raise ValueError("highs, lows and closes must have the same length")
    last = next((c for c in reversed([_finite(v) for v in closes]) if c is not None), None)
    if last is None:
        return []
    top, bottom = swing_points(highs, lows, window)
    start = len(highs) - lookback
    prices = sorted(
        [float(highs[i]) for i in top if i >= start]  # type: ignore[arg-type]
        + [float(lows[i]) for i in bottom if i >= start])  # type: ignore[arg-type]
    groups: list[list[float]] = []
    for price in prices:
        if groups and price - groups[-1][-1] <= tolerance * price:
            groups[-1].append(price)
        else:
            groups.append([price])
    found = [(math.fsum(g) / len(g), len(g)) for g in groups]
    above = [f for f in found if f[0] > last][:per_side]
    below = [f for f in found if f[0] <= last][-per_side:]
    return ([Level(RESISTANCE, price, touches) for price, touches in reversed(above)]
            + [Level(SUPPORT, price, touches) for price, touches in reversed(below)])


def pivot_points(
    high: float | None, low: float | None, close: float | None
) -> tuple[tuple[str, float], ...] | None:
    """Work out the classic pivot points from one day's high, low and close.

    ``PP = (high + low + close) / 3``, ``R1 = 2 PP - low``, ``S1 = 2 PP - high``,
    ``R2 = PP + (high - low)`` and ``S2 = PP - (high - low)``.

    :param high: The day's highest price.
    :param low: The day's lowest price.
    :param close: The day's closing price.
    :returns: ``(name, price)`` for R2, R1, PP, S1 and S2, highest first; ``None`` when a
        price is missing.
    """
    h, low_, c = _finite(high), _finite(low), _finite(close)
    if h is None or low_ is None or c is None:
        return None
    pp = (h + low_ + c) / 3
    return (("R2", pp + (h - low_)), ("R1", 2 * pp - low_), ("PP", pp),
            ("S1", 2 * pp - h), ("S2", pp - (h - low_)))


def fibonacci(
    highs: Sequence[float | None],
    lows: Sequence[float | None],
    first: int,
    last: int,
) -> Fibonacci | None:
    """Work out the Fibonacci retracement levels of the swing between two days.

    The swing is the highest high and the lowest low among the days ``first`` to ``last``
    (both included). A level is the price that has been retraced by the ratio: after a
    fall (the high comes first) it is counted up from the low, after a rise down from
    the high. ``low + ratio × (high − low)`` after a fall and ``high − ratio × (high − low)``
    after a rise.

    :param highs: Highest prices, oldest first.
    :param lows: Lowest prices, same length.
    :param first: Index of the first day of the range.
    :param last: Index of the last day of the range.
    :returns: The swing and its levels; ``None`` when the range holds fewer than two days
        with prices or the high equals the low.
    :raises ValueError: If the lists differ in length.
    """
    if len(highs) != len(lows):
        raise ValueError("highs and lows must have the same length")
    first, last = max(0, first), min(len(highs) - 1, last)
    days = [i for i in range(first, last + 1)
            if _finite(highs[i]) is not None and _finite(lows[i]) is not None]
    if len(days) < 2:
        return None
    high_index = max(days, key=lambda i: (float(highs[i]), -i))  # type: ignore[arg-type]
    low_index = min(days, key=lambda i: (float(lows[i]), i))  # type: ignore[arg-type]
    high, low = float(highs[high_index]), float(lows[low_index])  # type: ignore[arg-type]
    if high <= low:
        return None
    span = high - low
    if low_index < high_index:  # a rise: retracements fall back from the high
        levels = tuple((r, high - r * span) for r in FIB_RATIOS)
    else:  # a fall: retracements climb back from the low
        levels = tuple((r, low + r * span) for r in FIB_RATIOS)
    return Fibonacci(high_index, low_index, high, low, levels)
