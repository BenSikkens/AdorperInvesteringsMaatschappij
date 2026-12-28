"""Opening gaps: days that open outside the previous day's price range.

Pure Python, no Qt, no database. A **gap up** is a day whose opening price is above the
previous day's highest price; a **gap down** is a day that opens below the previous day's
lowest price. Between the two days the price did not trade at all, so the chart shows an
empty strip. The size is that strip as a percentage of the previous day's high (gap up) or
low (gap down). The data are the stored daily bars, so nothing here needs the network.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

UP = "up"
DOWN = "down"


@dataclass(frozen=True)
class Gap:
    """One opening gap.

    :param kind: :data:`UP` or :data:`DOWN`.
    :param index: Position of the day that opened with the gap.
    :param day: The date of that day.
    :param edge: The previous day's high (gap up) or low (gap down): the near side of the gap.
    :param open: The opening price of the day, the far side of the gap.
    :param percent: The size of the gap as a percentage of ``edge``; always positive.
    """

    kind: str
    index: int
    day: date
    edge: float
    open: float
    percent: float

    @property
    def name(self) -> str:
        """The display name, ``"Gap up"`` or ``"Gap down"``."""
        return "Gap up" if self.kind == UP else "Gap down"


def _number(value: float | None) -> float | None:
    """Return ``value`` as a float, or ``None`` when it is missing or not a finite number."""
    if value is None:
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def find_gaps(
    days: Sequence[date], opens: Sequence[float | None], highs: Sequence[float | None],
    lows: Sequence[float | None],
) -> list[Gap]:
    """Find every day that opened above the previous high or below the previous low.

    A day that touches the previous high or low exactly is not a gap. A day or a previous
    day with a missing price, or a previous price that is not above zero, is skipped.

    :param days: The dates, oldest first, one per bar.
    :param opens: The opening prices.
    :param highs: The highest prices.
    :param lows: The lowest prices.
    :returns: The gaps, oldest first; empty with fewer than two bars.
    :raises ValueError: If the lists differ in length.
    """
    if not len(days) == len(opens) == len(highs) == len(lows):
        raise ValueError("days, opens, highs and lows must have the same length")
    found: list[Gap] = []
    for i in range(1, len(days)):
        today = _number(opens[i])
        high, low = _number(highs[i - 1]), _number(lows[i - 1])
        if today is None:
            continue
        if high is not None and high > 0 and today > high:
            found.append(Gap(UP, i, days[i], high, today, (today - high) / high * 100))
        elif low is not None and low > 0 and today < low:
            found.append(Gap(DOWN, i, days[i], low, today, (low - today) / low * 100))
    return found


def describe_gap(by_index: dict[int, Gap], i: int) -> str:
    """Return the gap of bar ``i`` for the hover text.

    :param by_index: The gaps of a chart by their index.
    :param i: Bar index.
    :returns: For example ``"  Gap up 1.8% (open 102.00, previous high 100.20)"``, or an
        empty string on a day without a gap.
    """
    found = by_index.get(i)
    if found is None:
        return ""
    side = "high" if found.kind == UP else "low"
    return (f"  {found.name} {found.percent:.1f}% "
            f"(open {found.open:,.2f}, previous {side} {found.edge:,.2f})")
