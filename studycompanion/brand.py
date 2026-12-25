"""App mark, drawn in code: lines of text with one highlighted word."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap

INK = "#7a2a26"
PAPER = "#f6f1e6"
MARK = "#f1cf4a"


def paint_mark(p: QPainter, size: float, fill: str = INK):
    s = size / 64.0
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(fill))
    p.drawRoundedRect(QRectF(0, 0, size, size), 3 * s, 3 * s)
    p.setBrush(QColor(PAPER))
    for y, x1 in ((15, 52), (28, 28), (41, 44)):          # lines of text
        p.drawRect(QRectF(12 * s, y * s, (x1 - 12) * s, 5 * s))
    p.setBrush(QColor(MARK))                                # the spoken word
    p.drawRect(QRectF(30 * s, 25.5 * s, 22 * s, 10 * s))


def app_icon() -> QIcon:
    ic = QIcon()
    for sz in (16, 24, 32, 48, 64, 128, 256):
        pm = QPixmap(sz, sz)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        paint_mark(p, sz)
        p.end()
        ic.addPixmap(pm)
    return ic
