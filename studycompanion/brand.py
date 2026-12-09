"""App icon, drawn in code: an open book with sound waves rising from it."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap


def paint_mark(p: QPainter, size: float, accent: str = "#e2893b", bg: bool = True):
    s = size / 64.0
    p.setRenderHint(QPainter.Antialiasing)
    if bg:
        g = QLinearGradient(0, 0, size, size)
        g.setColorAt(0, QColor("#1d2238"))
        g.setColorAt(1, QColor("#0b0d16"))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(QRectF(0, 0, size, size), 14 * s, 14 * s)
    acc = QColor(accent)
    # sound waves
    pen = QPen(acc, 3.2 * s)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    for i, r in enumerate((7, 13, 19)):
        c = QColor(acc)
        c.setAlphaF(1.0 - i * 0.28)
        pen.setColor(c)
        p.setPen(pen)
        p.drawArc(QRectF(32 * s - r * s, 26 * s - r * s, 2 * r * s, 2 * r * s), 40 * 16, 100 * 16)
    # book
    page = QColor("#f2ede4")
    p.setPen(QPen(page, 3 * s, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    path = QPainterPath(QPointF(32 * s, 50 * s))
    path.cubicTo(QPointF(26 * s, 45 * s), QPointF(18 * s, 44 * s), QPointF(11 * s, 45 * s))
    path.lineTo(QPointF(11 * s, 31 * s))
    path.cubicTo(QPointF(18 * s, 30 * s), QPointF(26 * s, 31 * s), QPointF(32 * s, 36 * s))
    path.cubicTo(QPointF(38 * s, 31 * s), QPointF(46 * s, 30 * s), QPointF(53 * s, 31 * s))
    path.lineTo(QPointF(53 * s, 45 * s))
    path.cubicTo(QPointF(46 * s, 44 * s), QPointF(38 * s, 45 * s), QPointF(32 * s, 50 * s))
    path.closeSubpath()
    p.drawPath(path)
    p.drawLine(QPointF(32 * s, 36 * s), QPointF(32 * s, 50 * s))


def app_icon(accent: str = "#e2893b") -> QIcon:
    ic = QIcon()
    for sz in (16, 24, 32, 48, 64, 128, 256):
        pm = QPixmap(sz, sz)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        paint_mark(p, sz, accent)
        p.end()
        ic.addPixmap(pm)
    return ic
