"""Small reusable widgets used across the UI."""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (QAbstractButton, QButtonGroup, QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel,
                               QPushButton, QSizePolicy, QSlider, QVBoxLayout, QWidget)

from .theme import CURRENT, DEFAULT_THEME, PRESETS


def label(text: str, obj: str = "", wrap: bool = False) -> QLabel:
    lb = QLabel(text)
    if obj:
        lb.setObjectName(obj)
    lb.setWordWrap(wrap)
    return lb


def body(margins=(0, 0, 0, 0), spacing=12) -> tuple[QWidget, QVBoxLayout]:
    """A plain container: no frame, no fill. Regions are separated by rules, not boxes."""
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(*margins)
    lay.setSpacing(spacing)
    return w, lay


def rule() -> QFrame:
    d = QFrame()
    d.setObjectName("Rule")
    return d


def sheet(max_width: int) -> tuple[QWidget, QVBoxLayout]:
    """A page column centred on the desk; returns (outer widget, layout inside the sheet)."""
    outer = QWidget()
    h = QHBoxLayout(outer)
    h.setContentsMargins(24, 24, 24, 0)
    h.setSpacing(0)
    f = QFrame()
    f.setObjectName("Sheet")
    f.setMaximumWidth(max_width)
    f.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
    lay = QVBoxLayout(f)
    lay.setContentsMargins(0, 0, 0, 0)
    h.addStretch(1)
    h.addWidget(f, 100)
    h.addStretch(1)
    return outer, lay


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


class Segmented(QWidget):
    """Text choices in a row; the current one is underlined."""
    changed = Signal(str)

    def __init__(self, options: list[tuple[str, str]], spacing: int = 18):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(spacing)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: dict[str, QPushButton] = {}
        for key, text in options:
            b = QPushButton(text)
            b.setObjectName("SegBtn")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            self.group.addButton(b)
            self.buttons[key] = b
            b.clicked.connect(lambda _=False, k=key: self.changed.emit(k))
            lay.addWidget(b)
        lay.addStretch(1)

    def set(self, key: str):
        if key in self.buttons:
            self.buttons[key].setChecked(True)

    def value(self) -> str:
        for k, b in self.buttons.items():
            if b.isChecked():
                return k
        return ""


class RowButton(QAbstractButton):
    """A flat list row: name on the left, detail on the right, a filled square when active."""

    def __init__(self, title: str, caption: str = ""):
        super().__init__()
        self.title, self.caption = title, caption
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(40)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._hover = False

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        pal = CURRENT or PRESETS[DEFAULT_THEME]
        w, h = self.width(), self.height()
        if self._hover and not self.isChecked():
            p.fillRect(0, 0, w, h - 1, QColor(pal["surface2"]))
        p.fillRect(0, h - 1, w, 1, QColor(pal["border"]))
        if self.isChecked():
            p.fillRect(QRectF(0, (h - 8) / 2, 8, 8), QColor(pal["accent"]))
        f = QFont(self.font())
        f.setPixelSize(14)
        f.setWeight(QFont.Medium if self.isChecked() else QFont.Normal)
        p.setFont(f)
        p.setPen(QColor(pal["text"]))
        p.drawText(QRectF(20, 0, w - 20, h - 1), Qt.AlignVCenter | Qt.AlignLeft, self.title)
        f.setPixelSize(12)
        f.setWeight(QFont.Normal)
        p.setFont(f)
        p.setPen(QColor(pal["muted"]))
        p.drawText(QRectF(0, 0, w, h - 1), Qt.AlignVCenter | Qt.AlignRight, self.caption)
        p.end()

    def sizeHint(self):
        return QSize(200, 40)


class HairSlider(QSlider):
    """Horizontal slider drawn to match the page: hairline track, ink fill, ticks and a slim bar handle."""

    TICKS = 4   # interior tick marks (the two ends are always drawn)

    def __init__(self, orientation=Qt.Horizontal, accent: bool = False, ticks: bool = True):
        super().__init__(orientation)
        self._accent, self._ticks, self._hover = accent, ticks, False
        self.setAttribute(Qt.WA_Hover)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumHeight(24)

    def sizeHint(self):
        return QSize(120, 24)

    def enterEvent(self, e):
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self.update()
        super().leaveEvent(e)

    def paintEvent(self, _):
        pal = CURRENT or PRESETS[DEFAULT_THEME]
        ink, line, accent = QColor(pal["text"]), QColor(pal["border"]), QColor(pal["accent"])
        w, h = self.width(), self.height()
        pad, cy = 5, h // 2
        span = max(1, w - 2 * pad)
        lo, hi = self.minimum(), self.maximum()
        x = pad + (span * (self.value() - lo) // (hi - lo) if hi > lo else 0)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, False)
        if self._ticks and hi > lo:
            p.setPen(line)
            for i in range(self.TICKS + 2):
                tx = pad + span * i // (self.TICKS + 1)
                p.drawLine(tx, cy + 4, tx, cy + 6)
        p.fillRect(pad, cy, span, 1, line)                                   # hairline track
        fill = accent if self._accent else ink
        p.fillRect(pad, cy - 1, max(0, x - pad), 3, fill)                    # filled segment
        active = self.isEnabled() and (self._hover or self.isSliderDown())
        p.fillRect(x - 1, cy - 7, 3, 15, accent if active or self._accent else ink)   # bar handle
        if self.hasFocus():
            p.setPen(QPen(accent, 1, Qt.DotLine))
            p.setBrush(Qt.NoBrush)
            p.drawRect(x - 5, cy - 10, 10, 21)
        p.end()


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
        self.slider = HairSlider()
        self.slider.setRange(lo, hi)
        self.slider.setValue(value)
        self.slider.setCursor(Qt.PointingHandCursor)
        self.readout = QLabel(fmt(value))
        self.readout.setObjectName("Num")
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


class Toast(QFrame):
    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("Toast")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(18, 10, 18, 10)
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
        self.move((par.width() - self.width()) // 2, par.height() - self.height() - 92)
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
