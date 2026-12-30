"""How the height of a chart is divided between the price, the volume and the panels.

No Qt here: the chart window measures and draws, this module only calculates. The price chart
keeps at least :data:`PRICE_SHARE` of the height, the volume chart and every panel get at
least their minimum height, and when the panels do not fit only some are shown, starting at a
position the user can scroll.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

#: The least share of the chart height the price chart keeps.
PRICE_SHARE = 0.4

#: The least height of the volume chart and of a panel, in pixels.
MIN_HEIGHT = 80

#: How extra height is shared: the price chart, the volume chart and each panel.
PRICE_WEIGHT, VOLUME_WEIGHT, PANEL_WEIGHT = 4, 1, 2


@dataclass(frozen=True)
class Division:
    """The heights to give the charts.

    :param price: Height of the price chart.
    :param volume: Height of the volume chart.
    :param panels: Height of each shown panel, top to bottom.
    :param first: Position (among the panels that are on) of the first one shown.
    :param last_first: The highest useful ``first``; ``0`` when every panel fits.
    """

    price: int
    volume: int
    panels: tuple[int, ...]
    first: int
    last_first: int


def _fitting(minimums: Sequence[int], room: int) -> int:
    """Count how many panels, from the start, fit in ``room``; never fewer than one.

    :param minimums: The least height of each panel.
    :param room: Height available to them.
    :returns: The number that fits, ``0`` only without panels.
    """
    used = count = 0
    for minimum in minimums:
        if count and used + minimum > room:
            break
        used += minimum
        count += 1
    return count


def least_total(volume_min: int, panel_mins: Sequence[int], dates: int = 0) -> int:
    """Return the lowest chart height at which :func:`divide` can keep its promises.

    Below it, the price chart cannot keep its share while the volume chart and the tallest
    panel get their minimum height.

    :param volume_min: Least height of the volume chart.
    :param panel_mins: Least height of every panel that is switched on.
    :param dates: Height the dates under the lowest chart need.
    """
    below = volume_min + dates + max(panel_mins, default=0)
    total = math.ceil(below / (1 - PRICE_SHARE))
    while int(total * (1 - PRICE_SHARE)) < below:    # rounding in divide
        total += 1
    return total


def divide(total: int, volume_min: int, panel_mins: Sequence[int], first: int = 0,
           dates: int = 0) -> Division:
    """Divide the height of a chart.

    :param total: Height available to all charts together.
    :param volume_min: Least height of the volume chart.
    :param panel_mins: Least height of every panel that is switched on, top to bottom.
    :param first: Which of them the user scrolled to; kept in the useful range.
    :param dates: Height the dates under the lowest chart need; it comes out of the room of
        the volume and the panels, and the caller adds it to whichever is lowest.
    :returns: The heights (without ``dates``), and which panels are shown.
    """
    room = int(total * (1 - PRICE_SHARE)) - volume_min - dates
    # The furthest one can scroll: the first position from which all the rest fits.
    last_first = next((i for i in range(len(panel_mins))
                       if _fitting(panel_mins[i:], room) == len(panel_mins) - i), 0)
    first = min(max(first, 0), last_first)
    shown = panel_mins[first:first + _fitting(panel_mins[first:], room)]

    minimums = [volume_min, *shown]
    weights = [VOLUME_WEIGHT, *([PANEL_WEIGHT] * len(shown))]
    all_weights = PRICE_WEIGHT + sum(weights)
    others = [max(minimum, total * weight // all_weights)
              for minimum, weight in zip(minimums, weights, strict=True)]
    reserved = total - int(total * (1 - PRICE_SHARE))
    if total - dates - sum(others) < reserved:
        # Too tight for the usual shares: minimums first, then what is left of the rest.
        spare = max(total - reserved - dates - sum(minimums), 0)
        others = [minimum + spare * weight // sum(weights)
                  for minimum, weight in zip(minimums, weights, strict=True)]
    return Division(total - dates - sum(others), others[0], tuple(others[1:]), first, last_first)
