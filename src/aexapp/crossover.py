"""Golden Cross and Death Cross: where the 50-day average crosses the 200-day average.

Pure Python, no Qt, no database. The averages come from :mod:`aexapp.indicators`, computed
over the stored closes. A **Golden Cross** is the day the faster average (50 days) moves
above the slower one (200 days); a **Death Cross** is the day it moves below it. Both are
slow signals that only say the trend of the past months has turned; they predict nothing.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from aexapp import indicators

#: Periods of the faster and the slower average, in trading days.
FAST_PERIOD = 50
SLOW_PERIOD = 200
#: How many trading days a crossover counts as "recent" in the watchlist.
RECENT_DAYS = 10

GOLDEN = "golden"
DEATH = "death"
#: Display name of each kind.
NAMES = {GOLDEN: "Golden Cross", DEATH: "Death Cross"}


@dataclass(frozen=True)
class Crossover:
    """One crossing of the two averages.

    :param kind: :data:`GOLDEN` or :data:`DEATH`.
    :param index: Position in the closes of the first day on the new side.
    :param day: The date of that day.
    """

    kind: str
    index: int
    day: date

    @property
    def name(self) -> str:
        """The display name, ``"Golden Cross"`` or ``"Death Cross"``."""
        return NAMES[self.kind]


def find_crossovers(
    days: Sequence[date], closes: Sequence[float | None],
    fast: int = FAST_PERIOD, slow: int = SLOW_PERIOD,
) -> list[Crossover]:
    """Find every day the fast average crossed to the other side of the slow one.

    A crossing is the first day on a new side. Days where the two averages are exactly equal
    belong to neither side, so a touch that turns back is not a crossing. Days without both
    averages (the first ``slow - 1``, or around a missing close) are skipped.

    :param days: The dates, oldest first, one per close.
    :param closes: The closes, oldest first.
    :param fast: Period of the fast average.
    :param slow: Period of the slow average; must be larger than ``fast``.
    :returns: The crossings, oldest first; empty when there is too little history.
    :raises ValueError: If ``slow`` is not larger than ``fast``, or the lists differ in length.
    """
    if slow <= fast:
        raise ValueError("the slow period must be larger than the fast period")
    if len(days) != len(closes):
        raise ValueError("days and closes must have the same length")
    fast_line = indicators.sma(closes, fast)
    slow_line = indicators.sma(closes, slow)
    found: list[Crossover] = []
    side = 0
    for i, (a, b) in enumerate(zip(fast_line, slow_line, strict=True)):
        if a is None or b is None or a == b:
            continue
        now = 1 if a > b else -1
        if side and now != side:
            found.append(Crossover(GOLDEN if now > 0 else DEATH, i, days[i]))
        side = now
    return found


def recent_crossover(
    crossovers: Sequence[Crossover], count: int, within: int = RECENT_DAYS
) -> Crossover | None:
    """Return the latest crossing if it happened in the last few trading days.

    :param crossovers: Output of :func:`find_crossovers` for ``count`` closes.
    :param count: Number of closes, so the last day has index ``count - 1``.
    :param within: How many trading days back count as recent, today included.
    :returns: The crossing, or ``None`` if there is none or the latest is older.
    """
    if not crossovers:
        return None
    latest = crossovers[-1]
    return latest if latest.index >= count - within else None


def describe_crossover(by_index: dict[int, Crossover], i: int) -> str:
    """Return the crossing on bar ``i`` for the hover text.

    :param by_index: The crossings of a chart by their index.
    :param i: Bar index.
    :returns: For example ``"  Golden Cross"``, or an empty string on any other day.
    """
    found = by_index.get(i)
    return f"  {found.name}" if found else ""


def explain_crossover(name: str, crossover: Crossover, trading_days_ago: int) -> str:
    """Say in plain words what a recent crossing means, for a tooltip.

    :param name: The instrument's display name.
    :param crossover: The crossing.
    :param trading_days_ago: How many trading days before the last stored day it was.
    :returns: Two sentences: what happened and when, and what it does and does not tell.
    """
    when = "today" if trading_days_ago <= 0 else (
        "1 trading day ago" if trading_days_ago == 1 else f"{trading_days_ago} trading days ago")
    if crossover.kind == GOLDEN:
        what = "the shorter average rose above the longer one"
        meaning = "which some investors read as the trend turning up"
    else:
        what = "the shorter average fell below the longer one"
        meaning = "which some investors read as the trend turning down"
    return (f"{name}: {crossover.name} on {crossover.day.isoformat()} ({when}): {what}, "
            f"{meaning}. It looks at the past and does not predict the future.")
