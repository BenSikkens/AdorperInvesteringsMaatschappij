"""Make the logo images the app ships, from the design in ``packaging/logo``.

Run from the project root, only when the design changes::

    python scripts/make_logo.py <folder with the two fonts>

The folder holds ``Marcellus-Regular.ttf`` and ``Jost.ttf`` from
https://github.com/google/fonts (both under the Open Font License). Qt cannot draw the
design's curved motto or clip its shield by itself, and the app must not depend on installed
fonts, so the images are drawn once here and committed under ``src/aexapp/data/logo``.
"""

from __future__ import annotations

import os
import re
import struct
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import (  # noqa: E402
    QColor,
    QFont,
    QFontDatabase,
    QFontMetricsF,
    QGuiApplication,
    QImage,
    QPainter,
    QPainterPath,
    QTransform,
)
from PySide6.QtSvg import QSvgRenderer  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "packaging" / "logo"
TARGET = ROOT / "src" / "aexapp" / "data" / "logo"
#: Sizes of the small mark, in pixels; all of them go into the Windows icon too.
MARK_SIZES = (16, 32, 48, 64, 128, 256)
GREEN = QColor("#14382F")
GOLD = QColor("#B8923F")
RIBBON_TEXT = QColor("#0E2A23")


def font(family: str, pixels: int, weight: int = 400) -> QFont:
    """Make a font of one of the loaded families.

    :param family: The family name.
    :param pixels: The size in the units of the drawing.
    :param weight: 400 is normal; Jost is a variable font and takes others.
    """
    result = QFont(family)
    result.setPixelSize(pixels)
    result.setHintingPreference(QFont.PreferNoHinting)
    if weight != 400:
        result.setVariableAxis(QFont.Tag("wght"), float(weight))
    return result


def spread(text: str, used: QFont, width: float, baseline: float) -> QPainterPath:
    """Outline a line of text stretched over a width by the space between its letters.

    :param text: The line.
    :param used: Its font.
    :param width: Width from the first letter to the last.
    :param baseline: Height of the baseline.
    """
    metrics = QFontMetricsF(used)
    advances = [metrics.horizontalAdvance(c) for c in text]
    gap = (width - sum(advances)) / (len(text) - 1)
    path = QPainterPath()
    x = 0.0
    for letter, advance in zip(text, advances, strict=True):
        path.addText(QPointF(x, baseline), used, letter)
        x += advance + gap
    return path


def fill(painter: QPainter, path: QPainterPath, colour: QColor) -> None:
    """Fill the outlines of letters.

    The parts of a letter of a variable font overlap, which the default fill rule would
    leave as holes.
    """
    path.setFillRule(Qt.WindingFill)
    painter.fillPath(path, colour)


def along(text: str, used: QFont, curve: QPainterPath, spacing: float) -> QPainterPath:
    """Outline a line of text following a curve, centred on it.

    :param text: The line.
    :param used: Its font.
    :param curve: The line the baseline follows.
    :param spacing: Extra space after every letter.
    """
    metrics = QFontMetricsF(used)
    advances = [metrics.horizontalAdvance(c) + spacing for c in text]
    start = (curve.length() - sum(advances)) / 2
    path = QPainterPath()
    for letter, advance in zip(text, advances, strict=True):
        share = curve.percentAtLength(start + advance / 2)
        glyph = QPainterPath()
        glyph.addText(QPointF(-advance / 2, 0), used, letter)
        place = QTransform()
        place.translate(curve.pointAtPercent(share).x(), curve.pointAtPercent(share).y())
        place.rotate(-curve.angleAtPercent(share))    # Qt counts angles anticlockwise
        path.addPath(place.map(glyph))
        start += advance
    return path


def draw_crest(painter: QPainter, box: QRectF, serif: str) -> None:
    """Draw the coat of arms, with its shield clipped and its motto on the ribbon.

    :param painter: Where to draw.
    :param box: The rectangle to fill; its shape is 600 by 740.
    :param serif: The family of the motto.
    """
    svg = (SOURCE / "crest.svg").read_text(encoding="utf-8")
    head = svg[:svg.index("<defs>")]
    # The group inside the shield ends where the shield's gold border starts.
    clipped = re.search(
        r'<g clip-path="url\(#shield\)">\n(.*?)</g>\n(?=<path d="M110 170H)', svg, re.S)
    before = svg[svg.index("</defs>") + len("</defs>"):clipped.start()]
    after = re.sub(r'<path id="mottoLine".*?</text>\n', "", svg[clipped.end():], flags=re.S)

    def part(body: str) -> QSvgRenderer:
        return QSvgRenderer(QByteArray((head + body).encode("utf-8")))

    to_box = QTransform()
    to_box.translate(box.x(), box.y())
    to_box.scale(box.width() / 600, box.height() / 740)
    to_box.translate(0, 50)    # the drawing starts at y = -50
    part(before + "</svg>").render(painter, box)
    shield = QPainterPath(QPointF(110, 170))
    shield.lineTo(490, 170)
    shield.lineTo(490, 410)
    shield.cubicTo(490, 505, 410, 570, 300, 612)
    shield.cubicTo(190, 570, 110, 505, 110, 410)
    shield.closeSubpath()
    painter.save()
    painter.setClipPath(to_box.map(shield))
    part(clipped.group(1) + "</svg>").render(painter, box)
    painter.restore()
    part(after).render(painter, box)

    curve = QPainterPath(QPointF(108, 619))
    curve.quadTo(300, 712, 492, 619)
    motto = along("VAST OP DE WIERDE", font(serif, 23), curve, 3.5)
    fill(painter, to_box.map(motto), RIBBON_TEXT)


def draw_name(painter: QPainter, box: QRectF, serif: str, sans: str) -> None:
    """Draw the company name with the gold rule between its two words.

    :param painter: Where to draw.
    :param box: The rectangle to fill; its shape is 600 by 178.
    :param serif: The family of the first word.
    :param sans: The family of the second.
    """
    painter.save()
    painter.translate(box.topLeft())
    painter.scale(box.width() / 600, box.height() / 178)
    fill(painter, spread("ADORPER", font(serif, 124), 600, 96), GREEN)
    for left, right in ((0, 276), (324, 600)):
        painter.fillRect(QRectF(left, 125, right - left, 2), GOLD)
    diamond = QPainterPath(QPointF(300, 119))
    for x, y in ((307, 126), (300, 133), (293, 126)):
        diamond.lineTo(x, y)
    painter.fillPath(diamond, GOLD)
    fill(painter, spread("INVESTERINGSMAATSCHAPPIJ", font(sans, 27, 500), 600, 168), GREEN)
    painter.restore()


def canvas(width: int, height: int) -> tuple[QImage, QPainter]:
    """Make a transparent image and a smooth painter on it."""
    image = QImage(width, height, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    return image, painter


def png_bytes(image: QImage) -> bytes:
    """Return an image as the bytes of a PNG file."""
    buffer = QBuffer()
    buffer.open(QIODevice.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(buffer.data())


def icon_bytes(pngs: dict[int, bytes]) -> bytes:
    """Put PNG images of several sizes into one Windows icon file.

    :param pngs: The PNG bytes by size in pixels.
    """
    head = struct.pack("<HHH", 0, 1, len(pngs))
    offset = len(head) + 16 * len(pngs)
    entries, data = b"", b""
    for size, png in pngs.items():
        entries += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32,
                               len(png), offset + len(data))
        data += png
    return head + entries + data


def main(argv: list[str]) -> int:
    """Draw the horizontal logo, the mark in every size and the Windows icon.

    :param argv: The folder with the fonts.
    :returns: 0, or 2 when the fonts are missing.
    """
    if not argv:
        print(__doc__)
        return 2
    _app = QGuiApplication.instance() or QGuiApplication([])
    families = []
    for name in ("Marcellus-Regular.ttf", "Jost.ttf"):
        loaded = QFontDatabase.addApplicationFont(str(Path(argv[0]) / name))
        if loaded < 0:
            print(f"Cannot load {name} from {argv[0]}")
            return 2
        families.append(QFontDatabase.applicationFontFamilies(loaded)[0])
    serif, sans = families
    TARGET.mkdir(parents=True, exist_ok=True)

    # As in the design's horizontal form: crest 380 x 469, a gap of 64, the name 660 x 196.
    image, painter = canvas(1104, 469)
    draw_crest(painter, QRectF(0, 0, 380, 469), serif)
    draw_name(painter, QRectF(444, (469 - 196) / 2, 660, 196), serif, sans)
    painter.end()
    image.save(str(TARGET / "logo-horizontal.png"))

    mark = QSvgRenderer(str(SOURCE / "mark.svg"))
    pngs = {}
    for size in MARK_SIZES:
        image, painter = canvas(size, size)
        mark.render(painter, QRectF(0, 0, size, size))
        painter.end()
        pngs[size] = png_bytes(image)
        (TARGET / f"mark-{size}.png").write_bytes(pngs[size])
    (TARGET / "AI-mij.ico").write_bytes(icon_bytes(pngs))
    print(f"Wrote the logo and {len(MARK_SIZES)} sizes of the mark to {TARGET}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
