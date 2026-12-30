"""The house colours of the logo, and what the screens use them for.

The one place where the colours of the interface are defined; change one here and it
changes everywhere. No Qt. The colours of the lines in the charts are with the charts.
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
