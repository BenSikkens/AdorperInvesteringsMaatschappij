"""The company logo and the app's icon, from the images under ``aexapp/data/logo``.

The images are drawn from the design by ``scripts/make_logo.py``; nothing here needs the
design's fonts to be installed.
"""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QLabel

from aexapp.branding import APP_NAME

log = logging.getLogger(__name__)

#: Where the images are, in a checkout and in the packaged app.
LOGO_DIR = Path(__file__).resolve().parent.parent / "data" / "logo"
#: The crest with the company name beside it.
LOGO_FILE = LOGO_DIR / "logo-horizontal.png"
#: The sizes of the small mark (shield with graph and water).
MARK_SIZES = (16, 32, 48, 64, 128, 256)


def app_icon() -> QIcon:
    """Return the small mark as an icon for windows and the taskbar.

    :returns: An icon with every size; empty if the images are missing.
    """
    icon = QIcon()
    for size in MARK_SIZES:
        path = LOGO_DIR / f"mark-{size}.png"
        if path.is_file():
            icon.addFile(str(path), QSize(size, size))
    return icon


def logo_label(height: int, path: Path = LOGO_FILE) -> QLabel:
    """Make a label that shows the logo; a screen reader reads it as the company name.

    :param height: Height of the logo in pixels (of a screen at 100%).
    :param path: The image.
    :returns: The label; it shows the company name as text if the image cannot be read.
    """
    label = QLabel()
    label.setAccessibleName(APP_NAME)
    label.setAlignment(Qt.AlignCenter)
    image = QPixmap(str(path))
    if image.isNull():
        log.warning("The logo could not be read from %s", path)
        label.setText(APP_NAME)
        return label
    # Keep it sharp on a screen that is scaled up.
    ratio = label.devicePixelRatioF()
    shown = image.scaledToHeight(round(height * ratio), Qt.SmoothTransformation)
    shown.setDevicePixelRatio(ratio)
    label.setPixmap(shown)
    return label
