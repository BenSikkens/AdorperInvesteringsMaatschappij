"""Plain-language explanations of the chart indicators.

Pure data, no Qt: the chart window puts the short :attr:`Explanation.tip` in the tooltip
of each indicator control, and the indicator guide shows everything. The texts are written
for someone who has never used an indicator, so they avoid trade jargon; the few words that
cannot be avoided ("overbought", "trend") are explained in :data:`GLOSSARY`.

The explanations do not depend on the periods the user picks, because those can be changed:
they speak of "the number in the name" instead of a fixed number of days.

Every text exists in English and in Dutch (:mod:`aexapp.explanations_nl`). :func:`texts` gives
the set for a language, and an unknown language gives English, so a wrong value in the
settings file never causes an error.
"""

from __future__ import annotations

from dataclasses import dataclass

#: The languages the guide and the tooltips exist in, as stored in the settings (``language``).
LANGUAGES = ("en", "nl")
#: Used when no language was chosen or the stored value is not one of :data:`LANGUAGES`.
DEFAULT_LANGUAGE = "en"
#: How each language is named in the guide's language box, in that language itself.
LANGUAGE_NAMES = {"en": "English", "nl": "Nederlands"}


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
        "adx", "ADX (trend strength)",
        "A number from 0 to 100 that says how strong the trend is, whether it points up or "
        "down. Above 25 the trend is usually called strong, below it weak or absent.",
        "A panel of its own at the bottom with three lines. The thick black line is the ADX "
        "itself. The dashed green line (+DI) shows how strong the upward moves are, the "
        "dotted orange line (-DI) how strong the downward moves are. A dashed grey line "
        "marks 25.",
        "A black line above the grey line means the price is moving in one direction with "
        "force; below it, the price is mostly going sideways. Which direction it is: the "
        "green line above the orange line means up, the orange above the green means down. "
        "The hover line says strong or weak, and gives all three numbers. The number next "
        "to the box is how many days the lines look back.",
        "The ADX only measures strength, never direction, and it follows the price, so it "
        "rises late and falls back late. A falling ADX does not mean the price will turn. "
        "It does not predict the future.",
    ),
    Explanation(
        "stochastic", "Stochastic (position in the recent range)",
        "A number from 0 to 100 that says where the latest close lies between the lowest and "
        "the highest price of the last few days. Near 100 it is at the top of that range, "
        "near 0 at the bottom. Above 80 is often called overbought, below 20 oversold.",
        "A panel of its own at the bottom with two lines. The thick blue line (%K) is the "
        "position of the close in the recent range, smoothed over a few days. The dashed "
        "orange line (%D) is a slower average of the blue line. Dashed grey lines mark 20 "
        "and 80.",
        "A line above 80 means the price is close to its recent high, a line below 20 close "
        "to its recent low. When the blue line crosses the orange one, the price has changed "
        "direction a little; a crossing above 80 or below 20 gets the most attention. The "
        "hover line gives both numbers and the words overbought or oversold. The three "
        "numbers in the name are the days of the range, of the orange line and of the "
        "smoothing.",
        "In a strong trend the price can stay above 80 or below 20 for a long time, so a "
        "line in those areas is a reason to look closer, not a reason to trade. It moves "
        "fast and gives many false signals, and it does not predict the future.",
    ),
    Explanation(
        "obv", "On-Balance Volume (running total of volume)",
        "A running total of the shares traded. On a day the price closes higher than the day "
        "before, that day's volume is added; on a day it closes lower, it is subtracted. The "
        "idea is that real interest shows in the volume before it shows in the price.",
        "A panel of its own at the bottom with one thick line, under the same dates as the "
        "price chart. The line starts at 0 on the first day. A thin grey line marks 0. "
        "An index has no volume, so its panel stays empty.",
        "A line that rises together with the price says the rise has buyers behind it. If "
        "the price makes a new high but the line does not, or the price falls while the line "
        "rises, the two disagree and it is worth a closer look. Only the direction and the "
        "shape of the line matter, not its size, because the starting point is arbitrary. "
        "The hover line gives the value for the day.",
        "It treats every up day alike, however small the move, so one big day of volume can "
        "swing the line. It does not predict the future, and the two lines often disagree "
        "for weeks before anything happens, or nothing happens at all.",
    ),
    Explanation(
        "gaps", "Opening gaps",
        "Marks the days that opened above the highest price of the day before, or below its "
        "lowest price. Nothing was traded in the strip between the two days.",
        "A shaded box on the price chart over the empty strip between the candle of the "
        "day before and the candle of the day itself. A green box above the earlier candle is a "
        "gap up: the price opened higher than it ever traded the day before. An orange box "
        "below it is a gap down.",
        "The hover line names the gap and gives its size as a percentage of yesterday's "
        "highest price (gap up) or lowest price (gap down), with the opening price. A big "
        "gap usually comes with news that arrived overnight, such as company results. Many "
        "small gaps are normal and mean little.",
        "A gap says that something changed between two days, not what happens next. Prices "
        "often drift back into the gap, but not always. The data are daily, so the chart "
        "cannot show what happened during the day.",
    ),
    Explanation(
        "patterns", "Candlestick patterns",
        "Marks candles whose shape is a classic sign that the price may be about to turn: "
        "doji, hammer, hanging man, shooting star and bullish and bearish engulfing.",
        "A small mark next to the candle. A green triangle pointing up below the candle leans "
        "bullish (the price may rise), an orange triangle pointing down above it leans "
        "bearish (the price may fall) and a grey diamond above it is a doji, a candle that "
        "opened and closed at almost the same price, so buyers and sellers were even. A "
        "hammer has a small body and a long tail downwards after a fall; a hanging man looks "
        "the same but comes after a rise; a shooting star has a long tail upwards after a "
        "rise. In an engulfing pattern the body of a day covers the whole body of the day "
        "before, in the opposite direction.",
        "The hover line names the pattern and the way it leans. Look at the candles around it "
        "and at the volume before giving it any weight: a pattern after a long move, on a "
        "busy day, says more than one in the middle of a sideways stretch.",
        "These are rules of thumb drawn from the shape of one or two days. Many of them turn "
        "up by chance and the price often goes on the way it was going. A mark is a reason to "
        "look closer, not a reason to trade.",
    ),
    Explanation(
        "support", "Support and resistance",
        "Horizontal lines at prices where the price has turned around before. A support "
        "level is below the latest price: the price fell to it and bounced. A resistance "
        "level is above the latest price: the price rose to it and turned back.",
        "Dashed lines across the price chart, green for support and orange for resistance, "
        "each with the word and the price. They are found from the recent tops and bottoms "
        "of the last year: tops and bottoms that lie close together are joined into one "
        "line, and only the three nearest lines above and below the latest price are drawn.",
        "A line the price has turned at several times is more noteworthy than one it turned "
        "at once. Traders watch whether the price stops at a line again, or breaks through "
        "it; a line that is broken often changes sides, so old support becomes resistance. "
        "The latest price decides which side a line is on, so a line can switch label when "
        "the price crosses it.",
        "The lines describe the past. A price can bounce off a line, run through it or "
        "ignore it, and a line made of one touch means little. Tops that are fewer than "
        "five days old are not known yet, so the newest turn is missing. It does not "
        "predict the future.",
    ),
    Explanation(
        "pivots", "Pivot points",
        "Five price levels for the next trading day, worked out from the high, the low and "
        "the close of the last stored day. PP, the pivot, is their average; R1 and R2 lie "
        "above it and S1 and S2 below it.",
        "Dotted lines across the price chart, each with its name and price: orange for R1 "
        "and R2, dark grey for PP and green for S1 and S2. The lines belong to the day "
        "after the last one on the chart, and move when a new day is stored.",
        "Traders use them as rough marks for the day: a price above PP is seen as a "
        "stronger day and below PP as a weaker one, and R1, R2, S1 and S2 are places where "
        "the price might stall. The distance between the lines follows how far the price "
        "moved on the last day.",
        "They are only arithmetic on one day, so a quiet or an unusual last day gives "
        "lines that fit badly. Nothing makes the price respect them, and they do not "
        "predict the future.",
    ),
    Explanation(
        "fibonacci", "Fibonacci levels",
        "Three lines that cut a big up or down move into parts: the points where the price "
        "has given back 38.2%, 50% or 61.8% of the move. After a fall the lines count up "
        "from the lowest price, after a rise down from the highest.",
        "Dash-dotted purple lines across the price chart, each with its percentage and "
        "price. They are drawn for one move: the highest and lowest price of the latest "
        "120 days, or of two days you choose with the button next to the box.",
        "When a price turns back after a big move, some traders look at these three lines "
        "for the place where it might stop. Choose the two days around a clear high and "
        "low to make the lines fit the move you are looking at. A price that goes past "
        "the 61.8% line is seen as having given back most of the move.",
        "The numbers come from a habit and not from a law, and there are many other "
        "ratios in use. The move you pick decides where the lines are, so two people can "
        "draw different lines on the same chart. It does not predict the future.",
    ),
    Explanation(
        "divergence", "Divergence",
        "Marks the places where the price and the RSI disagree. The price sinks to a new low "
        "but the RSI does not, or the price climbs to a new high but the RSI does not. The "
        "move may be running out of strength.",
        "Two turning points of the price, a few days apart, are compared with the RSI on the "
        "same days. A dashed green line below the price, with the words Bullish divergence, "
        "joins two lows where the price went lower and the RSI went higher. A dashed orange "
        "line above the price, with Bearish divergence, joins two highs where the price went "
        "higher and the RSI went lower. The number next to it is how many days apart the two "
        "turning points may be.",
        "A bullish mark says the fall is losing strength, a bearish mark that the rise is. "
        "Some investors take it as an early hint of a turn, and wait for the price itself to "
        "turn before acting. The hover line gives the price and the RSI of both turning "
        "points. The RSI is worked out with the number of days set for the RSI, also when its "
        "panel is hidden.",
        "It is a hint, not a promise: in a strong trend the price can keep going for a long "
        "time after a mark. A turning point is only known a couple of days later, so the "
        "newest days never show one. It does not predict the future.",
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
    ("Divergence", "The price and the RSI move in different directions: one makes a new low or "
                   "high and the other does not."),
)

#: Shown at the end of the guide.
REMINDER = (
    "An indicator summarises past prices. It does not predict the future, and it is not "
    "advice to buy or sell."
)


#: Tooltips of the controls that are not an indicator themselves, by the name of the chart
#: window attribute that holds the control.
CONTROL_TIPS: dict[str, str] = {
    "overlay_button": "Choose which moving averages to show and how many days each one "
                      "looks back.",
    "band_button": "Choose how many days the bands look back and how wide they are.",
    "macd_button": "Choose how many days the fast average, the slow average and the signal "
                   "line look back.",
    "rsi_period": "How many days the RSI looks back. 14 is the usual choice.",
    "sar_step": "How fast the Parabolic SAR dots follow the price. 0.02 is the usual choice; "
                "a higher number follows more closely and flips more often.",
    "div_lookback": "The most days there may be between the two turning points that are "
                    "compared. 20 is the usual choice; a higher number finds more marks.",
    "atr_period": "How many days the ATR averages over. 14 is the usual choice.",
    "adx_period": "How many days the ADX looks back. 14 is the usual choice; a lower number "
                  "reacts faster and moves more.",
    "keys_button": "The keys that zoom and move the chart without a mouse. F1 shows them too.",
    "guide_button": "A short explanation, in plain words, of every indicator on this chart.",
    "settings_button": "Tick the indicators to show in every chart, all on one screen.",
}


@dataclass(frozen=True)
class GuideLabels:
    """The fixed words of the guide window around the explanations.

    :param window_title: Title of the window.
    :param heading: Heading at the top of the text.
    :param shows: Label before what an indicator shows.
    :param reading: Label before how to read it.
    :param caution: Label before what to keep in mind.
    :param words: Heading of the list of words.
    :param language: Label of the language box.
    :param close: Text of the Close button.
    """

    window_title: str
    heading: str
    shows: str
    reading: str
    caution: str
    words: str
    language: str
    close: str


#: The English labels of the guide.
LABELS = GuideLabels(
    window_title="Indicator guide",
    heading="Indicators in plain words",
    shows="What it shows.",
    reading="How to read it.",
    caution="Keep in mind.",
    words="Words used above",
    language="Language",
    close="Close",
)


@dataclass(frozen=True)
class Texts:
    """Everything the guide and the tooltips say, in one language.

    :param explanations: One :class:`Explanation` per indicator, in the order of the guide.
    :param glossary: ``(term, meaning)`` pairs.
    :param reminder: The closing reminder that an indicator is not advice.
    :param labels: The fixed words of the guide window.
    :param control_tips: Tooltips of the controls that are not indicators, by attribute name.
    """

    explanations: tuple[Explanation, ...]
    glossary: tuple[tuple[str, str], ...]
    reminder: str
    labels: GuideLabels
    control_tips: dict[str, str]


def normalise_language(value: object) -> str:
    """Turn a stored language value into one of :data:`LANGUAGES`.

    :param value: What the settings file holds: anything, including ``None``.
    :returns: ``value`` if it is a known language code (in any letter case), else
        :data:`DEFAULT_LANGUAGE`.
    """
    if isinstance(value, str) and value.strip().lower() in LANGUAGES:
        return value.strip().lower()
    return DEFAULT_LANGUAGE


def texts(language: object = DEFAULT_LANGUAGE) -> Texts:
    """Return all the guide and tooltip texts of a language.

    :param language: ``"en"`` or ``"nl"``; anything else gives English.
    :returns: The :class:`Texts` of that language.
    """
    if normalise_language(language) == "nl":
        from aexapp import explanations_nl as nl
        return Texts(nl.EXPLANATIONS, nl.GLOSSARY, nl.REMINDER, nl.LABELS, nl.CONTROL_TIPS)
    return Texts(EXPLANATIONS, GLOSSARY, REMINDER, LABELS, CONTROL_TIPS)


def explanation(key: str, language: object = DEFAULT_LANGUAGE) -> Explanation:
    """Return the explanation of one indicator.

    :param key: ``"sma"``, ``"ema"``, ``"bollinger"``, ``"rsi"``, ``"macd"``, ``"volume"``,
        ``"crossover"``, ``"atr"`` or ``"sar"``.
    :param language: ``"en"`` or ``"nl"``; anything else gives English.
    :returns: Its :class:`Explanation`.
    :raises KeyError: If ``key`` is not an indicator.
    """
    for item in texts(language).explanations:
        if item.key == key:
            return item
    raise KeyError(key)
