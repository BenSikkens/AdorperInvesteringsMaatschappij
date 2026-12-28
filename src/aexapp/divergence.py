"""Divergence between the price and the RSI: they turn in different directions.

Pure Python, no Qt, no database. The input is the stored closes and the RSI computed from
them (:func:`aexapp.indicators.rsi`). A **swing low** (or **swing high**) is a close that is
lower (higher) than the :data:`PIVOT_SPAN` closes on each side of it. Take two swing lows
that are at most ``lookback`` bars apart, one after the other:

* **bullish divergence**: the price made a *lower low* but the RSI a *higher low*, so the
  fall is losing strength;
* **bearish divergence**: the price made a *higher high* but the RSI a *lower high*, so the
  rise is losing strength.

It is a hint that a turn may be near, not a prediction. A swing needs :data:`PIVOT_SPAN`
closes after it, so the newest days can never be a swing yet.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

BULLISH = "bullish"
BEARISH = "bearish"

#: How many closes on each side must be less extreme for a close to count as a swing.
PIVOT_SPAN = 2
#: Default and accepted range of the look-back: the most bars between the two swings.
DEFAULT_LOOKBACK = 20
MIN_LOOKBACK = 5
MAX_LOOKBACK = 100


@dataclass(frozen=True)
class Divergence:
    """One divergence between two swings of the price.

    :param kind: :data:`BULLISH` or :data:`BEARISH`.
    :param first: Index of the earlier swing.
    :param second: Index of the later swing; the divergence is marked here.
    :param day: The date of the later swing.
    :param price_first: Close at the earlier swing.
    :param price_second: Close at the later swing.
    :param rsi_first: RSI at the earlier swing.
    :param rsi_second: RSI at the later swing.
    """

    kind: str
    first: int
    second: int
    day: date
    price_first: float
    price_second: float
    rsi_first: float
    rsi_second: float

    @property
    def name(self) -> str:
        """The display name, ``"Bullish divergence"`` or ``"Bearish divergence"``."""
        return "Bullish divergence" if self.kind == BULLISH else "Bearish divergence"


def clamp_lookback(value: float) -> int:
    """Return a look-back within the accepted range.

    :param value: Any number; a nan or other junk gives the default.
    :returns: A whole number from :data:`MIN_LOOKBACK` to :data:`MAX_LOOKBACK`.
    """
    try:
        number = float(value)
    except (TypeError, ValueError):
        return DEFAULT_LOOKBACK
    if not math.isfinite(number):
        return DEFAULT_LOOKBACK
    return min(MAX_LOOKBACK, max(MIN_LOOKBACK, int(number)))


def _finite(value: float | None) -> bool:
    """Return whether ``value`` is a real, finite number."""
    return value is not None and math.isfinite(value)


def _swings(closes: Sequence[float | None], rsi: Sequence[float | None],
            low: bool) -> list[int]:
    """Return the indices of the swing lows (or highs) that also have an RSI value.

    :param closes: The closes, oldest first.
    :param rsi: The RSI, one value per close.
    :param low: ``True`` for swing lows, ``False`` for swing highs.
    :returns: The indices, oldest first.
    """
    found = []
    for i in range(PIVOT_SPAN, len(closes) - PIVOT_SPAN):
        here = closes[i]
        if not _finite(here) or not _finite(rsi[i]):
            continue
        around = [closes[j] for j in range(i - PIVOT_SPAN, i + PIVOT_SPAN + 1) if j != i]
        if not all(_finite(c) for c in around):
            continue
        if all((here < c) if low else (here > c) for c in around):
            found.append(i)
    return found


def find_divergences(
    days: Sequence[date], closes: Sequence[float | None], rsi: Sequence[float | None],
    lookback: int = DEFAULT_LOOKBACK,
) -> list[Divergence]:
    """Find the bullish and bearish divergences between the price and the RSI.

    Only two swings that follow each other (no swing of the same kind between them) and are
    at most ``lookback`` bars apart are compared.

    :param days: The dates, oldest first, one per close.
    :param closes: The closes, oldest first.
    :param rsi: The RSI of each close (``None`` or nan where there is none yet).
    :param lookback: The most bars between the two swings; kept within 5..100.
    :returns: The divergences ordered by the later swing; empty when there are none.
    :raises ValueError: If the lists differ in length.
    """
    if not len(days) == len(closes) == len(rsi):
        raise ValueError("days, closes and rsi must have the same length")
    lookback = clamp_lookback(lookback)
    found: list[Divergence] = []
    for low, kind in ((True, BULLISH), (False, BEARISH)):
        swings = _swings(closes, rsi, low)
        for a, b in zip(swings, swings[1:], strict=False):
            if b - a > lookback:
                continue
            price_turn = closes[b] < closes[a] if low else closes[b] > closes[a]
            rsi_turn = rsi[b] > rsi[a] if low else rsi[b] < rsi[a]
            if price_turn and rsi_turn:
                found.append(Divergence(kind, a, b, days[b], float(closes[a]), float(closes[b]),
                                        float(rsi[a]), float(rsi[b])))
    return sorted(found, key=lambda item: item.second)


def describe_divergence(by_index: dict[int, Divergence], i: int, label: str = "RSI") -> str:
    """Return the divergence ending on bar ``i`` for the hover text.

    :param by_index: The divergences of a chart by the index of their later swing.
    :param i: Bar index.
    :param label: Name of the RSI, for example ``"RSI 14"``.
    :returns: For example ``"  Bullish divergence (price 95.20 below 97.00, RSI 14 34.1 above
        28.3)"``, or an empty string on any other day.
    """
    found = by_index.get(i)
    if found is None:
        return ""
    if found.kind == BULLISH:
        price, rsi = "below", "above"
    else:
        price, rsi = "above", "below"
    return (f"  {found.name} (price {found.price_second:,.2f} {price} {found.price_first:,.2f}, "
            f"{label} {found.rsi_second:.1f} {rsi} {found.rsi_first:.1f})")
