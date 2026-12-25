"""The Clipz icon: a play triangle and a download triangle that overlap.

The window's logo and every icon file (build/make_icon.py) are drawn from
here, so the PC and phone apps always match. Needs only Qt's drawing classes.
"""

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPainterPathStroker,
    QPen,
    QPolygonF,
)

GRID = 1024  # the icon is designed on a 1024 x 1024 grid
CORNER = 60  # how round the triangles' corners are
EDGE = "#cfdfd5"  # thin outline, so the white tile shows on white

# (corners, start colour, end colour)
PLAY = ([(293, 277), (293, 665), (621, 471)], "#b4ec3c", "#5fd23a")
DOWN = ([(383, 461), (731, 461), (557, 747)], "#12b76a", "#067647")


def triangle(corners):
    """The triangle's outline with round corners."""

    path = QPainterPath()
    path.addPolygon(QPolygonF([QPointF(x, y) for x, y in corners]))
    path.closeSubpath()
    stroker = QPainterPathStroker()
    stroker.setWidth(CORNER * 2)
    stroker.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return path.united(stroker.createStroke(path))


def gradient(corners, start, end):
    xs, ys = zip(*corners, strict=True)
    colours = QLinearGradient(min(xs), min(ys), max(xs), max(ys))
    colours.setColorAt(0, QColor(start))
    colours.setColorAt(1, QColor(end))
    return colours


def tile():
    """The icon's rounded square (a squircle, like phone icons)."""

    half = GRID / 2
    points = []
    for step in range(360):
        c, s = math.cos(math.radians(step)), math.sin(math.radians(step))
        points.append(
            QPointF(
                half + half * math.copysign(abs(c) ** 0.4, c),
                half + half * math.copysign(abs(s) ** 0.4, s),
            )
        )
    path = QPainterPath()
    path.addPolygon(QPolygonF(points))
    path.closeSubpath()
    return path


def canvas(size):
    image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    return image


def grid_painter(image):
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(image.width() / GRID, image.width() / GRID)
    painter.setPen(Qt.PenStyle.NoPen)
    return painter


def mark_image(size, zoom=1.0):
    """Just the two triangles, on a transparent background."""

    image = canvas(size)
    painter = grid_painter(image)
    painter.translate(GRID / 2, GRID / 2)
    painter.scale(zoom, zoom)
    painter.translate(-GRID / 2, -GRID / 2)
    painter.fillPath(triangle(PLAY[0]), gradient(*PLAY))
    # Multiply: the play triangle shows through the download one
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Multiply)
    painter.fillPath(triangle(DOWN[0]), gradient(*DOWN))
    painter.end()
    return image


def background_image(size, rounded=False):
    """The white background: a full square, or (rounded) the tile."""

    image = canvas(size)
    painter = grid_painter(image)
    white = QLinearGradient(0, 0, 0, GRID)
    white.setColorAt(0, QColor("#ffffff"))
    white.setColorAt(1, QColor("#eaf5ee"))

    if rounded:
        painter.setClipPath(tile())
        painter.fillRect(QRectF(0, 0, GRID, GRID), white)
        # Clipped to the tile, so only the inner half of the line shows
        painter.setPen(QPen(QColor(EDGE), 2 * max(8, 0.75 * GRID / size)))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(tile())
    else:
        painter.fillRect(QRectF(0, 0, GRID, GRID), white)
    painter.end()
    return image


def icon_image(size, rounded=False, zoom=1.0):
    """The whole icon. rounded: the PC's tile (phones round it themselves)."""

    image = background_image(size, rounded)
    painter = QPainter(image)
    painter.drawImage(0, 0, mark_image(size, zoom))
    painter.end()
    return image
