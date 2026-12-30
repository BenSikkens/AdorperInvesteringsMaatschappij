"""Give the whole app the house colours and the lettering of the logo for its headings."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication, QGroupBox, QLabel, QWidget

from aexapp import colours

log = logging.getLogger(__name__)

#: The font of the logo, shipped with the app (Open Font License, see the file beside it).
HEADING_FONT = Path(__file__).resolve().parent.parent / "data" / "fonts" / "Marcellus-Regular.ttf"
#: Its family name.
HEADING_FAMILY = "Marcellus"
#: Size of a heading, in points.
HEADING_POINTS = 15
#: Style of a heading inside rich text.
HEADING_CSS = f"font-family: '{HEADING_FAMILY}'; font-weight: 400;"

#: Headings and chosen rows of a table. It is set on the table, not on the whole app: a
#: style sheet on the app makes Qt restyle every widget and hides which style is in use.
TABLE_STYLE = (
    f"QHeaderView::section {{background: {colours.HEADER}; color: {colours.HEADER_TEXT};"
    f" border: none; border-right: 1px solid {colours.MEADOW_GREEN};"
    f" border-bottom: 2px solid {colours.HEADER_LINE}; padding: 4px 6px;}} "
    f"QTableView {{selection-background-color: {colours.SELECTION};"
    f" selection-color: {colours.TEXT};}} "
)


def load_fonts() -> bool:
    """Make the heading font known to Qt; needs the application to exist.

    :returns: ``False`` if it could not be read; headings then use the normal font.
    """
    if HEADING_FAMILY in QFontDatabase.families():
        return True
    if QFontDatabase.addApplicationFont(str(HEADING_FONT)) < 0:
        log.warning("The heading font could not be read from %s", HEADING_FONT)
        return False
    return True


def palette() -> QPalette:
    """Return the house colours as a Qt palette."""
    result = QPalette()
    for role, colour in (
        (QPalette.Window, colours.BACKGROUND), (QPalette.WindowText, colours.TEXT),
        (QPalette.Base, colours.BASE), (QPalette.AlternateBase, colours.ALTERNATE_BASE),
        (QPalette.Text, colours.TEXT), (QPalette.Button, colours.BUTTON),
        (QPalette.ButtonText, colours.TEXT), (QPalette.BrightText, colours.BASE),
        (QPalette.Highlight, colours.HIGHLIGHT),
        (QPalette.HighlightedText, colours.HIGHLIGHT_TEXT),
        (QPalette.ToolTipBase, colours.BASE), (QPalette.ToolTipText, colours.TEXT),
        (QPalette.PlaceholderText, colours.DISABLED_TEXT), (QPalette.Link, colours.LINK),
        (QPalette.LinkVisited, colours.LINK), (QPalette.Light, colours.BASE),
        (QPalette.Midlight, colours.ALTERNATE_BASE), (QPalette.Mid, colours.BORDER),
        (QPalette.Dark, colours.BORDER), (QPalette.Shadow, colours.TEXT),
    ):
        result.setColor(role, QColor(colour))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        result.setColor(QPalette.Disabled, role, QColor(colours.DISABLED_TEXT))
    return result


def apply_theme(app: QApplication) -> None:
    """Give the app the same look on every system, also when the system is set to dark.

    :param app: The application.
    """
    hints = app.styleHints()
    if hasattr(hints, "setColorScheme"):    # Qt 6.8 and newer; keeps title bars light
        hints.setColorScheme(Qt.ColorScheme.Light)
    app.setStyle("Fusion")    # the one style that follows a palette on every system
    app.setPalette(palette())
    load_fonts()


def heading_font() -> QFont:
    """Return the font of a heading."""
    load_fonts()
    return QFont(HEADING_FAMILY, HEADING_POINTS)


def make_heading(label: QLabel) -> None:
    """Letter a label as a heading.

    :param label: The label.
    """
    load_fonts()
    label.setStyleSheet(f"{HEADING_CSS} font-size: {HEADING_POINTS}pt;")


def letter_group_title(group: QGroupBox) -> None:
    """Letter the title of a group as a heading, and leave what is in it as it is.

    :param group: The group, with its controls already in it.
    """
    normal = QApplication.font()
    group.setFont(heading_font())
    for child in group.findChildren(QWidget):
        child.setFont(normal)
