"""Small reusable widgets used across the UI."""
from __future__ import annotations

import math

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QButtonGroup, QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel,
                               QPushButton, QSizePolicy, QSlider, QVBoxLayout, QWidget)


def label(text: str, obj: str = "", wrap: bool = False) -> QLabel:
    lb = QLabel(text)
    if obj:
        lb.setObjectName(obj)
    lb.setWordWrap(wrap)
    return lb


def card(obj: str = "Card", margins=(18, 16, 18, 16), spacing=12) -> tuple[QFrame, QVBoxLayout]:
    f = QFrame()
    f.setObjectName(obj)
    lay = QVBoxLayout(f)
    lay.setContentsMargins(*margins)
    lay.setSpacing(spacing)
    return f, lay


def divider() -> QFrame:
    d = QFrame()
    d.setObjectName("Divider")
    return d


def hrow(*widgets, spacing=8, stretch_at: int | None = None) -> QHBoxLayout:
    lay = QHBoxLayout()
    lay.setSpacing(spacing)
    lay.setContentsMargins(0, 0, 0, 0)
    for i, w in enumerate(widgets):
        if w is None:
            lay.addStretch(1)
        elif isinstance(w, QWidget):
            lay.addWidget(w)
        else:
            lay.addLayout(w)
    return lay


class Segmented(QFrame):
    changed = Signal(str)

    def __init__(self, options: list[tuple[str, str]]):
        super().__init__()
        self.setObjectName("Segmented")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(4)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: dict[str, QPushButton] = {}
        for key, text in options:
            b = QPushButton(text)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            self.group.addButton(b)
            self.buttons[key] = b
            b.clicked.connect(lambda _=False, k=key: self.changed.emit(k))
            lay.addWidget(b)

    def set(self, key: str):
        if key in self.buttons:
            self.buttons[key].setChecked(True)

    def value(self) -> str:
        for k, b in self.buttons.items():
            if b.isChecked():
                return k
        return ""


class PresetCard(QPushButton):
    """A checkable card with a title, subtitle and an optional mono caption."""

    def __init__(self, title: str, sub: str = "", caption: str = ""):
        super().__init__()
        self.setObjectName("PresetCard")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(1)
        t = QLabel(title)
        t.setAlignment(Qt.AlignCenter)
        t.setStyleSheet("font-weight:600;font-size:13px;background:transparent;")
        lay.addWidget(t)
        if sub:
            s = QLabel(sub)
            s.setObjectName("Fine")
            s.setAlignment(Qt.AlignCenter)
            s.setStyleSheet("background:transparent;")
            lay.addWidget(s)
        if caption:
            c = QLabel(caption)
            c.setObjectName("Mono")
            c.setAlignment(Qt.AlignCenter)
            c.setStyleSheet("font-size:10px;background:transparent;")
            lay.addWidget(c)
        for lb in self.findChildren(QLabel):
            lb.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setMinimumHeight(58 if caption else 50)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)


class SliderRow(QWidget):
    """[icon/label] ───●──── value"""

    valueChanged = Signal(int)

    def __init__(self, text: str, lo: int, hi: int, value: int, fmt=lambda v: str(v), label_w: int = 70):
        super().__init__()
        self.fmt = fmt
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)
        self.name = QLabel(text)
        self.name.setObjectName("Muted")
        self.name.setFixedWidth(label_w)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(lo, hi)
        self.slider.setValue(value)
        self.slider.setCursor(Qt.PointingHandCursor)
        self.readout = QLabel(fmt(value))
        self.readout.setObjectName("Mono")
        self.readout.setFixedWidth(52)
        self.readout.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        lay.addWidget(self.name)
        lay.addWidget(self.slider, 1)
        lay.addWidget(self.readout)
        self.slider.valueChanged.connect(self._changed)

    def _changed(self, v):
        self.readout.setText(self.fmt(v))
        self.valueChanged.emit(v)

    def value(self) -> int:
        return self.slider.value()

    def setValue(self, v: int):
        self.slider.setValue(v)


class Ring(QWidget):
    """Circular progress ring used by the focus timer."""

    def __init__(self, size: int = 168):
        super().__init__()
        self.setFixedSize(size, size)
        self._progress = 0.0
        self.track = QColor("#333")
        self.color = QColor("#e8c65a")

    def setColors(self, track: str, color: str):
        self.track, self.color = QColor(track), QColor(color)
        self.update()

    def setProgress(self, v: float):
        self._progress = max(0.0, min(1.0, v))
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(8, 8, self.width() - 16, self.height() - 16)
        pen = QPen(self.track, 7)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.drawArc(r, 0, 360 * 16)
        if self._progress > 0:
            pen.setColor(self.color)
            p.setPen(pen)
            p.drawArc(r, 90 * 16, int(-360 * 16 * self._progress))
        p.end()


class Visualizer(QWidget):
    """Gentle animated bars showing the current soundscape (purely decorative)."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(34)
        self.active = False
        self.speed = 10.0
        self.color = QColor("#e8c65a")
        self.track = QColor("#333")
        self._t = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def setColors(self, track, color):
        self.track, self.color = QColor(track), QColor(color)

    def _tick(self):
        if self.active or self._t == 0:
            self._t += 0.05 * (0.6 + self.speed / 25)
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        n = 48
        w = self.width() / n
        h = self.height()
        for i in range(n):
            if self.active:
                a = 0.5 + 0.5 * math.sin(self._t * 3 + i * 0.35) * math.sin(self._t * 1.3 + i * 0.11)
                bh = 4 + (h - 6) * abs(a)
                c = QColor(self.color)
                c.setAlphaF(0.35 + 0.55 * abs(a))
            else:
                bh = 3
                c = self.track
            p.setPen(Qt.NoPen)
            p.setBrush(c)
            p.drawRoundedRect(QRectF(i * w + w * 0.25, (h - bh) / 2, w * 0.5, bh), 1.5, 1.5)
        p.end()


class Toast(QFrame):
    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("Toast")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 10, 16, 10)
        self.lbl = QLabel("")
        lay.addWidget(self.lbl)
        self.eff = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.eff)
        self.anim = QPropertyAnimation(self.eff, b"opacity", self)
        self.anim.setDuration(220)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.hide_timer = QTimer(self)
        self.hide_timer.setSingleShot(True)
        self.hide_timer.timeout.connect(self._fade_out)
        self._hide_connected = False
        self.hide()

    def show_message(self, text: str, ms: int = 2800):
        self.lbl.setText(text)
        self.adjustSize()
        par = self.parentWidget()
        self.move((par.width() - self.width()) // 2, par.height() - self.height() - 28)
        self.show()
        self.raise_()
        self.anim.stop()
        if self._hide_connected:
            self.anim.finished.disconnect(self.hide)
            self._hide_connected = False
        self.anim.setStartValue(self.eff.opacity() if self.isVisible() else 0.0)
        self.anim.setEndValue(1.0)
        self.anim.start()
        self.hide_timer.start(ms)

    def _fade_out(self):
        self.anim.stop()
        self.anim.setStartValue(1.0)
        self.anim.setEndValue(0.0)
        if not self._hide_connected:
            self.anim.finished.connect(self.hide)
            self._hide_connected = True
        self.anim.start()
