"""The house colours of the logo, and what the screens use them for.

The one place where the colours of the interface and of the charts are defined; change one
here and it changes everywhere. No Qt.
"""

from __future__ import annotations

# The colours of the logo design.
WIERDE_GREEN = "#14382F"
OLD_GOLD = "#B8923F"
LIGHT_GOLD = "#D9B766"
MEADOW_GREEN = "#5C8A5A"
RIVER_BLUE = "#3F7390"
CHALK_WHITE = "#F4F0E4"

#: Windows and dialogs, and the text on them.
BACKGROUND = CHALK_WHITE
TEXT = WIERDE_GREEN
#: Tables, lists and input fields, and every other row of them.
BASE = "#FCFAF4"
ALTERNATE_BASE = "#EFE9DA"
#: Buttons and their edges.
BUTTON = "#EAE3CF"
BORDER = "#6F7F70"
#: Text of what cannot be used.
DISABLED_TEXT = "#5A655C"
#: The chosen rows of tables and lists: pale, so that gain and loss stay readable on them.
SELECTION = "#D6E4D2"
#: Marks of Qt's own style (focus, ticks, progress) and selected text in fields.
HIGHLIGHT = WIERDE_GREEN
HIGHLIGHT_TEXT = CHALK_WHITE
#: The frame around the control that has the keyboard focus, and its fill.
FOCUS = "#2F5F7A"
FOCUS_FILL = "#DCE8EC"
#: Table headings, and the gold line under them.
HEADER = WIERDE_GREEN
HEADER_TEXT = CHALK_WHITE
HEADER_LINE = OLD_GOLD
LINK = "#2F5F7A"
#: Rising and falling prices; always with a sign or an arrow too.
GAIN = "#0B6B2D"
LOSS = "#A4121F"
#: Banners; their words say what is wrong.
WARNING_BACKGROUND = "#FBEBBF"
WARNING_TEXT = "#5C4400"
ERROR_BACKGROUND = "#F8DEDC"
ERROR_TEXT = "#6B0F1A"

#: Every pair of text and background the screens show, for the contrast test.
TEXT_PAIRS = (
    (TEXT, BACKGROUND), (TEXT, BASE), (TEXT, ALTERNATE_BASE), (TEXT, BUTTON),
    (TEXT, SELECTION), (TEXT, FOCUS_FILL), (DISABLED_TEXT, BACKGROUND),
    (HIGHLIGHT_TEXT, HIGHLIGHT), (HEADER_TEXT, HEADER), (LINK, BACKGROUND), (LINK, BASE),
    (GAIN, BASE), (GAIN, ALTERNATE_BASE), (GAIN, SELECTION),
    (LOSS, BASE), (LOSS, ALTERNATE_BASE), (LOSS, SELECTION), (LOSS, BACKGROUND),
    (WARNING_TEXT, WARNING_BACKGROUND), (ERROR_TEXT, ERROR_BACKGROUND),
)

# The charts. Every line colour has at least 3 to 1 against the chart background, and lines
# that can be shown together differ in dash style, width or position as well as colour.

#: Behind every chart and panel.
CHART_BACKGROUND = BASE
#: Axes, their numbers, the legends and the line of the index in a comparison.
CHART_AXIS = TEXT
#: Grid, reference levels (RSI 30 and 70, zero lines) and the crosshair.
CHART_REFERENCE = BORDER
#: Outlines and other marks that must stand out from the dots and bars.
CHART_INK = "#111111"

_BLUE = "#0066A1"
_VERMILION = "#C04E00"
_GREEN = "#00805E"
_OCHRE = "#916300"
_PURPLE = "#7B3294"

#: Candles: rising ones are hollow and falling ones filled.
UP_COLOUR = GAIN
DOWN_COLOUR = LOSS
#: Moving averages: solid blue for the SMA, dashed ochre for the EMA.
SMA_COLOUR = _BLUE
EMA_COLOUR = _OCHRE
RSI_COLOUR = _PURPLE
ATR_COLOUR = "#8C510A"
#: ADX panel: a thick dark line for the ADX, +DI dashed, -DI dotted.
ADX_COLOUR = CHART_INK
PLUS_DI_COLOUR = _GREEN
MINUS_DI_COLOUR = _VERMILION
#: Stochastic panel: %K thick, %D thinner and dashed.
STOCH_K_COLOUR = _BLUE
STOCH_D_COLOUR = _VERMILION
OBV_COLOUR = "#005F73"
#: Price levels: the kinds differ by line style and label too.
LEVEL_SUPPORT_COLOUR = _GREEN
LEVEL_RESISTANCE_COLOUR = _VERMILION
LEVEL_PIVOT_COLOUR = "#333333"
LEVEL_FIB_COLOUR = _PURPLE
#: Bollinger Bands, and how strong their shading is (0 to 255).
BAND_COLOUR = _GREEN
BAND_FILL_ALPHA = 40
#: Volume bars: ordinary days light, spikes dark, with a near-black average line.
VOLUME_COLOUR = "#8A978A"
SPIKE_COLOUR = "#8A3B00"
VOLUME_AVG_COLOUR = CHART_INK
#: Marks: what they mean is also in their shape, position or label.
GOLDEN_COLOUR = SAR_UP_COLOUR = GAP_UP_COLOUR = _GREEN
DEATH_COLOUR = SAR_DOWN_COLOUR = GAP_DOWN_COLOUR = _VERMILION
PATTERN_UP_COLOUR = DIVERGENCE_UP_COLOUR = _GREEN
PATTERN_DOWN_COLOUR = DIVERGENCE_DOWN_COLOUR = _VERMILION
PATTERN_NEUTRAL_COLOUR = "#555555"
#: MACD panel: blue MACD, dashed signal, histogram above and below zero.
MACD_COLOUR = _BLUE
SIGNAL_COLOUR = _OCHRE
HISTOGRAM_UP = GAIN
HISTOGRAM_DOWN = LOSS
#: Compared stocks, used in this order together with the dash styles of the comparison.
COMPARE_PALETTE = (_BLUE, _VERMILION, _GREEN, "#A8487A", _OCHRE, "#2A7DB5", "#5B2E91")

#: Every colour a line or mark is drawn in, for the contrast test.
CHART_MARKS = (
    CHART_AXIS, CHART_REFERENCE, UP_COLOUR, DOWN_COLOUR, SMA_COLOUR, EMA_COLOUR, RSI_COLOUR,
    ATR_COLOUR, ADX_COLOUR, PLUS_DI_COLOUR, MINUS_DI_COLOUR, STOCH_K_COLOUR, STOCH_D_COLOUR,
    OBV_COLOUR, LEVEL_PIVOT_COLOUR, LEVEL_FIB_COLOUR, BAND_COLOUR, SPIKE_COLOUR,
    PATTERN_NEUTRAL_COLOUR, MACD_COLOUR, SIGNAL_COLOUR, *COMPARE_PALETTE,
)


def contrast(first: str, second: str) -> float:
    """Return the contrast ratio of two colours, as the accessibility guidelines define it.

    :param first: A colour as ``#RRGGBB``.
    :param second: Another one.
    :returns: From 1 (the same) to 21 (black on white).
    """
    def luminance(colour: str) -> float:
        parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        linear = [p / 12.92 if p <= 0.03928 else ((p + 0.055) / 1.055) ** 2.4 for p in parts]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    low, high = sorted((luminance(first), luminance(second)))
    return (high + 0.05) / (low + 0.05)
