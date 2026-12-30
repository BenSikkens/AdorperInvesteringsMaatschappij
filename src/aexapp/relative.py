"""How a stock does compared with the AEX: relative performance and relative strength.

Pure Python and numpy, no Qt and no database: it takes stored closes.

*Relative strength* is the stock's close divided by the AEX close, rebased to 100 on the
first day, so a line that rises means the stock is doing better than the index and a line
that falls means worse. The watchlist shows its change over 1 month, 3 months and 1 year as
a percentage, and the comparison chart draws the whole line, so the two always agree.

Closes are used as stored, like everywhere else in the app.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

import numpy as np

from aexapp.chartdata import REFERENCE_SYMBOL, RebasedSeries, range_start

#: The periods shown in the watchlist, as keys of :data:`aexapp.chartdata.RANGES`.
PERIODS = ("1M", "3M", "1Y")

#: How many calendar days after the start of a period the first usable day may be. A stock
#: with a shorter history has no figure for that period, instead of one for a shorter one.
MAX_START_GAP_DAYS = 7


@dataclass(frozen=True)
class RelativePerformance:
    """A stock against the AEX over one period.

    :param pct: Change of the relative strength line in percent: how much better (positive)
        or worse (negative) the stock did than the AEX.
    :param stock_pct: The stock's own change over the period, in percent.
    :param ref_pct: The AEX's change over the same days, in percent.
    :param start: First day of the comparison.
    :param end: Last day of the comparison.
    """

    pct: float
    stock_pct: float
    ref_pct: float
    start: date
    end: date


def relative_performance(
    stock: Mapping[date, float], ref: Mapping[date, float], label: str
) -> RelativePerformance | None:
    """Compare a stock with the AEX over one period ending on their latest common day.

    The relative strength change is ``(stock end / stock start) / (AEX end / AEX start) - 1``,
    which is exactly how far the relative strength line of the comparison chart has moved.

    :param stock: The stock's closes by day.
    :param ref: The AEX's closes by day.
    :param label: A period such as ``"3M"``, a key of :data:`aexapp.chartdata.RANGES`
        other than ``"Max"``.
    :returns: The comparison, or ``None`` when there is not enough history for the whole
        period, or the closes cannot be divided.
    """
    common = sorted(set(stock) & set(ref))
    if len(common) < 2:
        return None
    end = common[-1]
    wanted = range_start(end, label)
    if wanted is None:
        return None
    eligible = [day for day in common if day >= wanted]
    start = eligible[0]
    if start == end or (start - wanted).days > MAX_START_GAP_DAYS:
        return None
    if not (stock[start] > 0 and ref[start] > 0 and stock[end] > 0 and ref[end] > 0):
        return None
    stock_ratio = stock[end] / stock[start]
    ref_ratio = ref[end] / ref[start]
    return RelativePerformance(
        (stock_ratio / ref_ratio - 1) * 100, (stock_ratio - 1) * 100,
        (ref_ratio - 1) * 100, start, end,
    )


def relative_strength_lines(
    series: Sequence[RebasedSeries], reference_symbol: str = REFERENCE_SYMBOL
) -> dict[str, np.ndarray]:
    """Work out the relative strength line of each stock in a rebased comparison.

    Every series starts at 100 on the same day, so each stock's line is its rebased values
    divided by the index's, times 100: a start of 100, rising when the stock does better.

    :param series: The rebased series of one comparison, including the index.
    :param reference_symbol: Ticker of the index to divide by.
    :returns: The line of each stock by ticker, one value per day; empty when the index is
        not among the series.
    """
    reference = next((s for s in series if s.symbol == reference_symbol), None)
    if reference is None:
        return {}
    return {
        s.symbol: s.values / reference.values * 100.0
        for s in series if s.symbol != reference_symbol
    }


def describe_relative(
    name: str, label: str, rel: RelativePerformance, benchmark: str = "AEX"
) -> str:
    """Say in plain words how a stock did against an index over a period.

    :param name: The stock's name.
    :param label: The period, for example ``"3M"``.
    :param rel: The comparison.
    :param benchmark: What the index is called.
    :returns: For example ``"ASML Holding rose 10.00% over 3M, the AEX rose 4.00%: 5.77%
        better than the AEX."``.
    """
    def move(pct: float) -> str:
        return f"rose {pct:.2f}%" if pct >= 0 else f"fell {abs(pct):.2f}%"

    if round(rel.pct, 2) == 0:
        verdict = f"the same as the {benchmark}"
    else:
        side = "better" if rel.pct > 0 else "worse"
        verdict = f"{abs(rel.pct):.2f}% {side} than the {benchmark}"
    return (
        f"{name} {move(rel.stock_pct)} over {label}, "
        f"the {benchmark} {move(rel.ref_pct)}: {verdict}."
    )
