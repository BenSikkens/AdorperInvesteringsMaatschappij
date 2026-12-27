"""Plain-language explanations of the chart indicators.

Pure data, no Qt: the chart window puts the short :attr:`Explanation.tip` in the tooltip
of each indicator control, and the indicator guide shows everything. The texts are written
for someone who has never used an indicator, so they avoid trade jargon; the few words that
cannot be avoided ("overbought", "trend") are explained in :data:`GLOSSARY`.

The explanations do not depend on the periods the user picks, because those can be changed:
they speak of "the number in the name" instead of a fixed number of days.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Explanation:
    """What one indicator is, in plain words.

    :param key: Short identifier: ``"sma"``, ``"ema"``, ``"bollinger"``, ``"rsi"``,
        ``"macd"``, ``"volume"``, ``"crossover"``, ``"atr"`` or ``"sar"``.
    :param name: The name as shown on the chart controls.
    :param tip: One or two sentences for a tooltip.
    :param shows: What the indicator shows.
    :param reading: How to read it on the chart.
    :param caution: What it cannot tell you.
    """

    key: str
    name: str
    tip: str
    shows: str
    reading: str
    caution: str


EXPLANATIONS: tuple[Explanation, ...] = (
    Explanation(
        "sma", "SMA (simple moving average)",
        "The average closing price of the last few days (the number in the name). "
        "It smooths out the daily ups and downs so you can see the direction.",
        "The average of the closing prices over the last few days; the number in the name "
        "is how many days. Each day the average moves one day forward.",
        "The line moves more slowly than the price. When the price is above the line, "
        "prices have lately been higher than their recent average; below it, lower. "
        "A line that slopes up means the trend is up, one that slopes down means it is down.",
        "It looks only backwards, so it turns after the price has already turned. "
        "A longer period gives a smoother but slower line.",
    ),
    Explanation(
        "ema", "EMA (exponential moving average)",
        "Like the simple average, but recent days count for more, so it reacts sooner when "
        "the price changes direction.",
        "An average of the closing prices over the last few days, where the newest days "
        "get more weight than the older ones.",
        "Read it like the simple average: price above the line is lately higher than usual, "
        "below is lower. Because it follows the price more closely, it turns earlier.",
        "Reacting sooner also means more false alarms: a short dip can make it turn "
        "even though the trend has not changed.",
    ),
    Explanation(
        "bollinger", "Bollinger Bands",
        "A band around the average price. It is wide when the price has been swinging a lot "
        "and narrow when it has been calm. Near the top edge the price is high compared "
        "with recent days, near the bottom edge it is low.",
        "Three lines: the average price in the middle, and an upper and a lower line a "
        "few typical daily swings above and below it. The shaded area between them is "
        "where the price usually stays.",
        "A price close to the upper line is high compared with the last few weeks, close to "
        "the lower line it is low. A band that gets narrower means the price has become "
        "calm; a wider band means it is swinging more.",
        "Touching an edge is not a signal to buy or sell: in a strong trend the price can "
        "follow an edge for a long time.",
    ),
    Explanation(
        "rsi", "RSI (relative strength index)",
        "A number from 0 to 100 that compares recent rises with recent falls. Above 70 the "
        "price has risen fast and may be due for a pause (overbought). Below 30 it has fallen "
        "fast and may be due for a bounce (oversold).",
        "A number between 0 and 100, drawn in a panel of its own under the volume. It "
        "compares how much the price rose on its up days with how much it fell on its "
        "down days, over the last few days (the number in the name).",
        "The dashed lines mark 30 and 70. Above 70 the price has risen fast and may be due "
        "for a pause (overbought); below 30 it has fallen fast and may be due for a "
        "bounce (oversold). Around 50 the ups and downs are about equal.",
        "A price can stay overbought or oversold for a long time during a strong trend, so "
        "the line crossing 70 or 30 is a reason to look closer, not a reason to act.",
    ),
    Explanation(
        "macd", "MACD (moving average convergence divergence)",
        "Compares a fast and a slow average of the price. When the blue line crosses above "
        "the orange line the recent trend is turning up; crossing below, turning down. "
        "The bars show the gap between the two lines.",
        "The gap between a fast and a slow average of the price (the blue line), a "
        "smoothed version of that gap (the dashed orange line) and bars that show how "
        "far apart the two lines are, drawn in a panel at the bottom.",
        "When the blue line moves above the orange line, the recent price movement is "
        "turning upwards; when it moves below, downwards. Green bars above zero and red "
        "bars below it show whether the blue line is above or below the orange one, and "
        "bars that shrink mean the two lines are coming together.",
        "Like the averages it is built from, it follows the price and is late at "
        "turning points. In a price that moves sideways it crosses back and forth often "
        "without meaning much.",
    ),
    Explanation(
        "volume", "Volume average",
        "The average number of shares traded per day over the last few days (the number "
        "next to it). Bars that rise far above the line, marked orange, are unusually busy days.",
        "How many shares changed hands each day, as bars, with a line for the average of the "
        "last few days. A day with more than twice the average is marked as a spike.",
        "A price move on a busy day is backed by many buyers and sellers, so it says more "
        "than the same move on a quiet day. The hover line shows today's volume as a multiple "
        "of the average, and adds the word SPIKE when it is more than twice as busy.",
        "A busy day does not say whether the price will go up or down. Spikes often come with "
        "news, or when large investors trade on a set date. Indices have no volume.",
    ),
    Explanation(
        "crossover", "Golden Cross and Death Cross",
        "Marks the days a faster average of the closing price moves above (Golden Cross) or "
        "below (Death Cross) a slower one. Slow signals that the trend of the past months "
        "may be turning.",
        "Two averages of the closing price: a faster one over roughly the last ten weeks and "
        "a slower one over roughly the last forty. A Golden Cross is the day the faster one "
        "moves above the slower one, a Death Cross the day it moves below it.",
        "A green triangle with the words Golden Cross marks a day the trend of the past "
        "months turned from down to up. An orange triangle with Death Cross marks a turn "
        "from up to down. The hover line names the day. On the watchlist, a recent one is "
        "shown in the Signal column.",
        "The averages look backwards, so the price has often moved a long way by the time "
        "the cross appears. Crosses are rare, and in a price that moves sideways they can "
        "come in pairs that cancel each other. They do not predict the future.",
    ),
    Explanation(
        "atr", "ATR (average true range)",
        "How many euros the price typically moves in a day, averaged over the last few days "
        "(the number in the name). A higher line means bigger swings. It does not say whether "
        "the price will rise or fall.",
        "A line in a panel of its own at the bottom, in euros. Each day counts the full "
        "distance the price covered, from the lowest to the highest price, and a jump from the "
        "previous close counts too. The line is the average of that over the last few days.",
        "A rising line means the price has started to swing more; a falling line, that it has "
        "become calmer. The label names the latest value: a stock with an ATR of 2 euros "
        "typically moves about 2 euros a day. Some investors keep a stop-loss (a price at "
        "which they sell to limit a loss) a few times that distance below the current price, "
        "so that an ordinary day does not trigger it.",
        "It measures the size of the moves, not their direction. A high value after a big "
        "drop or a big rise is normal and fades again. Compare it only with the same stock's "
        "own past: a cheap stock moves fewer euros than an expensive one.",
    ),
    Explanation(
        "sar", "Parabolic SAR",
        "Dots that follow the price. Dots below the candles mean the price has been rising; "
        "dots above them mean it has been falling. A larger diamond marks the day the dots "
        "jump to the other side.",
        "A row of dots on the price chart, one a day. In a rising price the dots sit below "
        "the candles and creep upwards; in a falling price they sit above and creep down. "
        "They speed up the longer the trend lasts. When the price touches a dot, the dots "
        "jump to the other side of the price and a larger diamond marks that day.",
        "Dots below the price: the trend is up. Dots above: the trend is down. Some "
        "investors use the dot as a level to sell at (a trailing stop-loss), because it "
        "rises with the price but never falls back. The hover line gives the dot's price and "
        "adds the word flipped on the day of a jump. The number next to it sets how fast the "
        "dots follow the price: a higher number follows more closely and jumps more often.",
        "In a price that moves sideways the dots jump back and forth all the time and mean "
        "little. It follows the price, so it is late at turning points. It does not predict "
        "the future.",
    ),
)

#: Words used in the explanations that need a plain definition: ``(term, meaning)``.
GLOSSARY: tuple[tuple[str, str], ...] = (
    ("Closing price", "The price of the last trade of a trading day."),
    ("Trading day", "A day the stock exchange is open; weekends and holidays do not count."),
    ("Average", "Add the prices up and divide by how many there are."),
    ("Trend", "The general direction the price has been moving in: up, down or sideways."),
    ("Overbought", "The price has gone up fast, and some investors expect it to pause or drop."),
    ("Oversold", "The price has gone down fast, and some investors expect it to bounce back."),
)

#: Shown at the end of the guide.
REMINDER = (
    "An indicator summarises past prices. It does not predict the future, and it is not "
    "advice to buy or sell."
)


def explanation(key: str) -> Explanation:
    """Return the explanation of one indicator.

    :param key: ``"sma"``, ``"ema"``, ``"bollinger"``, ``"rsi"``, ``"macd"``, ``"volume"``,
        ``"crossover"``, ``"atr"`` or ``"sar"``.
    :returns: Its :class:`Explanation`.
    :raises KeyError: If ``key`` is not an indicator.
    """
    for item in EXPLANATIONS:
        if item.key == key:
            return item
    raise KeyError(key)
