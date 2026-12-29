"""Candlestick patterns: doji, hammer, hanging man, shooting star and engulfing.

Pure Python, no Qt, no database. Every pattern is found from the stored daily open, high,
low and close, so nothing here needs the network. The rules are deliberately simple and are
the usual textbook ones; they are written down here so the marks on the chart can be checked.

For one candle, the **body** is the distance between the open and the close, the **range** is
high minus low, the **upper shadow** is the high minus the top of the body and the **lower
shadow** is the bottom of the body minus the low.

- **Doji**: the body is at most 10% of the range (the open and the close are almost equal).
- **Hammer**: a small body (10% to 33% of the range) in the upper part of the candle, a lower
  shadow of at least twice the body and an upper shadow no longer than the body, after a fall.
- **Hanging man**: the same shape as the hammer, but after a rise.
- **Shooting star**: a small body (10% to 33% of the range) in the lower part, an upper shadow
  of at least twice the body and a lower shadow no longer than the body, after a rise.
- **Bullish engulfing**: a falling day (close below open) followed by a rising day whose body
  covers the whole body of the day before and is larger.
- **Bearish engulfing**: a rising day followed by a falling day whose body covers the whole
  body of the day before and is larger.

"After a fall" and "after a rise" mean that the close of the day before is below, or above,
the close :data:`TREND_DAYS` days earlier. A candle gets at most one name: engulfing first,
then the single-candle shapes, then the doji. A day with a missing price, or with no range at
all (high equal to low), is skipped.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

DOJI = "doji"
HAMMER = "hammer"
HANGING_MAN = "hanging_man"
SHOOTING_STAR = "shooting_star"
BULLISH_ENGULFING = "bullish_engulfing"
BEARISH_ENGULFING = "bearish_engulfing"

#: What each kind is called on the chart, and whether it leans bullish, bearish or neither.
NAMES = {
    DOJI: "Doji", HAMMER: "Hammer", HANGING_MAN: "Hanging man",
    SHOOTING_STAR: "Shooting star", BULLISH_ENGULFING: "Bullish engulfing",
    BEARISH_ENGULFING: "Bearish engulfing",
}
BULLISH = "bullish"
BEARISH = "bearish"
NEUTRAL = "neutral"
BIAS = {
    DOJI: NEUTRAL, HAMMER: BULLISH, HANGING_MAN: BEARISH, SHOOTING_STAR: BEARISH,
    BULLISH_ENGULFING: BULLISH, BEARISH_ENGULFING: BEARISH,
}

#: A body of at most this share of the range makes a doji.
DOJI_BODY = 0.10
#: The body of a hammer, hanging man or shooting star is at most this share of the range.
SMALL_BODY = 1 / 3
#: Days looked back to decide whether a candle comes after a rise or a fall.
TREND_DAYS = 5


@dataclass(frozen=True)
class Pattern:
    """One candlestick pattern.

    :param kind: One of the kind constants, for example :data:`HAMMER`.
    :param index: Position of the candle that completes the pattern.
    :param day: The date of that candle.
    """

    kind: str
    index: int
    day: date

    @property
    def name(self) -> str:
        """The display name, for example ``"Hanging man"``."""
        return NAMES[self.kind]

    @property
    def bias(self) -> str:
        """``"bullish"``, ``"bearish"`` or ``"neutral"``: which way the pattern leans."""
        return BIAS[self.kind]


def _number(value: float | None) -> float | None:
    """Return ``value`` as a float, or ``None`` when it is missing or not a finite number."""
    if value is None:
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _trend(closes: list[float | None], i: int) -> str | None:
    """Say whether the day before ``i`` came after a rise (``"up"``), a fall or neither."""
    if i - 1 - TREND_DAYS < 0:
        return None
    now, then = closes[i - 1], closes[i - 1 - TREND_DAYS]
    if now is None or then is None or now == then:
        return None
    return "up" if now > then else "down"


def _single(o: float, h: float, low: float, c: float, trend: str | None) -> str | None:
    """Classify one candle on its own, with the trend before it; ``None`` if it has no name."""
    span = h - low
    body = abs(c - o)
    upper, lower = h - max(o, c), min(o, c) - low
    if body <= DOJI_BODY * span:
        return DOJI
    if body > SMALL_BODY * span:
        return None
    if lower >= 2 * body and upper <= body:
        return HAMMER if trend == "down" else HANGING_MAN if trend == "up" else None
    if upper >= 2 * body and lower <= body and trend == "up":
        return SHOOTING_STAR
    return None


def find_patterns(
    days: Sequence[date], opens: Sequence[float | None], highs: Sequence[float | None],
    lows: Sequence[float | None], closes: Sequence[float | None],
) -> list[Pattern]:
    """Find the candlestick patterns in a series of daily bars.

    :param days: The dates, oldest first, one per bar.
    :param opens: The opening prices.
    :param highs: The highest prices.
    :param lows: The lowest prices.
    :param closes: The closing prices.
    :returns: The patterns, oldest first, at most one per day; empty when there are none.
    :raises ValueError: If the lists differ in length.
    """
    if not len(days) == len(opens) == len(highs) == len(lows) == len(closes):
        raise ValueError("days, opens, highs, lows and closes must have the same length")
    o = [_number(v) for v in opens]
    h = [_number(v) for v in highs]
    low = [_number(v) for v in lows]
    c = [_number(v) for v in closes]
    found: list[Pattern] = []
    for i in range(len(days)):
        if None in (o[i], h[i], low[i], c[i]) or h[i] <= low[i]:
            continue
        kind = None
        if i > 0 and None not in (o[i - 1], c[i - 1]):
            prev_o, prev_c = o[i - 1], c[i - 1]
            body, prev_body = abs(c[i] - o[i]), abs(prev_c - prev_o)
            if prev_c < prev_o and c[i] > o[i] and o[i] <= prev_c and c[i] >= prev_o \
                    and body > prev_body:
                kind = BULLISH_ENGULFING
            elif prev_c > prev_o and c[i] < o[i] and o[i] >= prev_c and c[i] <= prev_o \
                    and body > prev_body:
                kind = BEARISH_ENGULFING
        if kind is None:
            kind = _single(o[i], h[i], low[i], c[i], _trend(c, i))
        if kind is not None:
            found.append(Pattern(kind, i, days[i]))
    return found


def describe_pattern(by_index: dict[int, Pattern], i: int) -> str:
    """Return the pattern of bar ``i`` for the hover text.

    :param by_index: The patterns of a chart by their index.
    :param i: Bar index.
    :returns: For example ``"  Hammer (bullish)"``, ``"  Doji (neutral)"``, or an empty string
        on a day without a pattern.
    """
    found = by_index.get(i)
    if found is None:
        return ""
    return f"  {found.name} ({found.bias})"
