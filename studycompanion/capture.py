"""Region capture: freeze every screen, let the user drag a rectangle, return the crop."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, Qt, Signal, QObject
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter, QPen, QPixmap, QCursor
from PySide6.QtWidgets import QWidget


class _Overlay(QWidget):
    picked = Signal(QImage)
    cancelled = Signal()

    def __init__(self, screen, shot: QPixmap, accent: str):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setCursor(Qt.CrossCursor)
        self.setMouseTracking(True)
        self.shot = shot
        self.accent = QColor(accent)
        self.origin: QPoint | None = None
        self.rect_sel = QRect()
        self.mouse = QPoint()
        self.setScreen(screen)
        self.setGeometry(screen.geometry())

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.cancelled.emit()

    def mousePressEvent(self, e):
        if e.button() == Qt.RightButton:
            self.cancelled.emit()
            return
        self.origin = e.position().toPoint()
        self.rect_sel = QRect(self.origin, self.origin)
        self.update()

    def mouseMoveEvent(self, e):
        self.mouse = e.position().toPoint()
        if self.origin is not None:
            self.rect_sel = QRect(self.origin, self.mouse).normalized()
        self.update()

    def mouseReleaseEvent(self, e):
        if self.origin is None:
            return
        r = self.rect_sel
        self.origin = None
        if r.width() < 8 or r.height() < 8:
            self.rect_sel = QRect()
            self.update()
            return
        dpr = self.shot.devicePixelRatio()
        src = QRect(int(r.x() * dpr), int(r.y() * dpr), int(r.width() * dpr), int(r.height() * dpr))
        self.picked.emit(self.shot.copy(src).toImage())

    def paintEvent(self, _):
        p = QPainter(self)
        p.drawPixmap(self.rect(), self.shot)
        p.fillRect(self.rect(), QColor(5, 6, 12, 140))
        r = self.rect_sel
        if not r.isNull():
            dpr = self.shot.devicePixelRatio()
            src = QRect(int(r.x() * dpr), int(r.y() * dpr), int(r.width() * dpr), int(r.height() * dpr))
            p.drawPixmap(r, self.shot, src)
            p.setPen(QPen(self.accent, 2))
            p.drawRect(r.adjusted(0, 0, -1, -1))
            # size tag
            tag = f"{src.width()} × {src.height()}"
            p.setFont(QFont("Consolas", 9))
            tr = p.fontMetrics().boundingRect(tag).adjusted(-6, -3, 6, 3)
            tr.moveTopLeft(QPoint(r.left(), max(0, r.top() - tr.height() - 4)))
            p.fillRect(tr, self.accent)
            p.setPen(QColor("#111"))
            p.drawText(tr, Qt.AlignCenter, tag)
        else:
            # hint banner + crosshair
            p.setPen(QPen(QColor(255, 255, 255, 60), 1, Qt.DashLine))
            p.drawLine(0, self.mouse.y(), self.width(), self.mouse.y())
            p.drawLine(self.mouse.x(), 0, self.mouse.x(), self.height())
            msg = "Drag over the text you want read aloud   ·   Esc to cancel"
            p.setFont(QFont("Segoe UI", 11))
            br = p.fontMetrics().boundingRect(msg).adjusted(-18, -10, 18, 10)
            br.moveCenter(QPoint(self.width() // 2, 48))
            p.setRenderHint(QPainter.Antialiasing)
            p.setBrush(QColor(20, 22, 34, 230))
            p.setPen(QPen(self.accent, 1))
            p.drawRoundedRect(br, 10, 10)
            p.setPen(QColor("#f3f0ea"))
            p.drawText(br, Qt.AlignCenter, msg)
        p.end()


class RegionCapture(QObject):
    captured = Signal(QImage)
    cancelled = Signal()

    def __init__(self, accent: str = "#e8c65a"):
        super().__init__()
        self.accent = accent
        self.overlays: list[_Overlay] = []

    def start(self):
        if self.overlays:
            return
        cursor_screen = QGuiApplication.screenAt(QCursor.pos())
        for screen in QGuiApplication.screens():
            shot = screen.grabWindow(0)
            ov = _Overlay(screen, shot, self.accent)
            ov.picked.connect(self._picked)
            ov.cancelled.connect(self._cancel)
            self.overlays.append(ov)
            ov.show()
            ov.raise_()
            if screen is cursor_screen:
                ov.activateWindow()
                ov.setFocus()

    def _close(self):
        for ov in self.overlays:
            ov.close()
        self.overlays = []

    def _picked(self, img: QImage):
        self._close()
        self.captured.emit(img)

    def _cancel(self):
        self._close()
        self.cancelled.emit()
