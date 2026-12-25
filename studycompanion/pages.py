"""Library and Settings pages."""
from __future__ import annotations

import os
import time

from PySide6.QtCore import QSettings, Qt, Signal
from PySide6.QtGui import QColor, QFontDatabase, QPixmap
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QFrame, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget)

from . import icons
from .storage import Entry, Library
from .theme import DEFAULT_THEME, PRESETS, canonical
from .widgets import Segmented, SliderRow, body, hrow, label, rule, sheet


def _ago(ts: float) -> str:
    d = time.time() - ts
    if d < 60:
        return "just now"
    if d < 3600:
        return f"{int(d // 60)} min ago"
    if d < 86400:
        return f"{int(d // 3600)} h ago"
    if d < 86400 * 7:
        return f"{int(d // 86400)} d ago"
    return time.strftime("%b %d, %Y", time.localtime(ts))


SOURCE_LABEL = {"capture": "Screen snip", "clipboard": "Clipboard snip", "paste": "Pasted text",
                "file": "Image file", "typed": "Typed"}


# ======================================================================= library
class EntryRow(QFrame):
    openRequested = Signal(str)
    deleteRequested = Signal(str)
    pinRequested = Signal(str)

    def __init__(self, e: Entry, colors: dict):
        super().__init__()
        self.setObjectName("EntryRow")
        self.setCursor(Qt.PointingHandCursor)
        self.eid = e.id
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 16, 0, 16)
        lay.setSpacing(20)
        if e.thumb and os.path.exists(e.thumb):
            thumb = QLabel()
            thumb.setFixedSize(104, 68)
            thumb.setAlignment(Qt.AlignCenter)
            thumb.setStyleSheet(f"border:1px solid {colors['border']};")
            thumb.setPixmap(QPixmap(e.thumb).scaled(100, 64, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            lay.addWidget(thumb, 0, Qt.AlignTop)
        mid = QVBoxLayout()
        mid.setSpacing(4)
        mid.addWidget(label(e.display_title, "H3"))
        snippet = e.text.strip().replace("\n", " ")
        if snippet.startswith(e.display_title.rstrip("…")):
            snippet = snippet[len(e.display_title.rstrip("…")):].strip()
        mid.addWidget(label((snippet[:150] + "…") if len(snippet) > 150 else snippet, "Muted", wrap=True))
        prog = (e.position / max(1, e.words - 1)) if e.words > 1 else 0
        pin = "  ·  pinned" if e.pinned else ""
        mid.addWidget(label(f"{SOURCE_LABEL.get(e.source, e.source)}  ·  {e.words} words  ·  "
                            f"{int(prog * 100)}% read  ·  {_ago(e.created)}{pin}", "Eyebrow"))
        lay.addLayout(mid, 1)
        side = QVBoxLayout()
        side.setSpacing(0)
        for text, tip, sig in (("Unpin" if e.pinned else "Pin", "Pinned entries are kept forever", self.pinRequested),
                               ("Delete", "Delete this entry", self.deleteRequested)):
            b = QPushButton(text)
            b.setObjectName("Small")
            b.setToolTip(tip)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, sg=sig: sg.emit(self.eid))
            side.addWidget(b, 0, Qt.AlignRight)
        side.addStretch(1)
        lay.addLayout(side)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.openRequested.emit(self.eid)


class LibraryPage(QWidget):
    openEntry = Signal(str)

    def __init__(self, library: Library):
        super().__init__()
        self.lib = library
        self.colors: dict = {}
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        col, sh = sheet(820)
        outer.addWidget(col)
        head = QHBoxLayout()
        head.setContentsMargins(56, 36, 56, 14)
        t = QVBoxLayout()
        t.setSpacing(4)
        t.addWidget(label("Library", "H1"))
        self.count = label("", "Eyebrow")
        t.addWidget(self.count)
        head.addLayout(t)
        head.addStretch(1)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search")
        self.search.setFixedWidth(220)
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.refresh)
        head.addWidget(self.search, 0, Qt.AlignBottom)
        sh.addLayout(head)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.inner = QWidget()
        self.list = QVBoxLayout(self.inner)
        self.list.setContentsMargins(56, 0, 56, 24)
        self.list.setSpacing(0)
        self.scroll.setWidget(self.inner)
        sh.addWidget(rule())
        sh.addWidget(self.scroll, 1)

    def set_colors(self, c: dict):
        self.colors = c
        self.refresh()

    def refresh(self):
        while self.list.count():
            it = self.list.takeAt(0)
            w = it.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        q = self.search.text().strip().lower()
        items = [e for e in self.lib.entries if not q or q in e.text.lower() or q in e.title.lower()]
        items.sort(key=lambda e: (not e.pinned, -e.created))
        n = len(self.lib.entries)
        self.count.setText(f"{n} saved" if n else "Nothing saved yet")
        if not items:
            msg = "Nothing matches that search." if q else (
                "Nothing here yet.\nEverything you snip, paste or open is saved here automatically, "
                "with your reading position.")
            em = label(msg, "EmptyState", wrap=True)
            em.setAlignment(Qt.AlignCenter)
            em.setMinimumHeight(240)
            self.list.addWidget(em)
        for e in items[:150]:
            c = EntryRow(e, self.colors)
            c.openRequested.connect(self.openEntry)
            c.deleteRequested.connect(self._delete)
            c.pinRequested.connect(self._pin)
            self.list.addWidget(c)
        self.list.addStretch(1)

    def _delete(self, eid):
        self.lib.remove(eid)
        self.refresh()

    def _pin(self, eid):
        e = self.lib.get(eid)
        if e:
            self.lib.update(eid, pinned=not e.pinned)
            self.refresh()


# ======================================================================= settings
class SettingsPage(QWidget):
    changed = Signal(str)          # which group changed: voice|capture|hotkeys|reading|theme|timer|audio
    testVoice = Signal()

    def __init__(self, settings: QSettings):
        super().__init__()
        self.s = settings
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        col, sh = sheet(900)
        outer.addWidget(col)
        head = QVBoxLayout()
        head.setContentsMargins(56, 36, 56, 14)
        head.addWidget(label("Settings", "H1"))
        sh.addLayout(head)
        sh.addWidget(rule())
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        sh.addWidget(scroll, 1)
        inner = QWidget()
        scroll.setWidget(inner)
        root = QVBoxLayout(inner)
        root.setContentsMargins(56, 0, 56, 32)
        root.setSpacing(0)
        for title, note, w in (("Voice", "Who reads to you.", self._voice_card()),
                               ("Capture", "How text gets into the reader.", self._capture_card()),
                               ("Reading", "How the page looks.", self._reading_card()),
                               ("Shortcuts", "Work from any app.", self._hotkey_card()),
                               ("Appearance", "Pick a theme, then adjust.", self._theme_card()),
                               ("Timer", "Session and break lengths.", self._timer_card())):
            row = QHBoxLayout()
            row.setContentsMargins(0, 24, 0, 24)
            row.setSpacing(32)
            left = QVBoxLayout()
            left.setSpacing(4)
            left.setContentsMargins(0, 0, 0, 0)
            left.addWidget(label(title, "H2"))
            left.addWidget(label(note, "Fine", wrap=True))
            left.addStretch(1)
            lw = QWidget()
            lw.setFixedWidth(180)
            lw.setLayout(left)
            row.addWidget(lw, 0, Qt.AlignTop)
            row.addWidget(w, 1)
            root.addLayout(row)
            root.addWidget(rule())
        root.addStretch(1)

    # helpers
    def _check(self, key: str, text: str, default: bool, group: str, hint: str = "") -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        cb = QCheckBox(text)
        cb.setChecked(self.s.value(key, default, type=bool))
        cb.toggled.connect(lambda v: (self.s.setValue(key, v), self.changed.emit(group)))
        lay.addWidget(cb)
        if hint:
            h = label(hint, "Fine", wrap=True)
            h.setContentsMargins(24, 0, 0, 0)
            lay.addWidget(h)
        return w

    def _field(self, text: str, w: QWidget) -> QHBoxLayout:
        lb = label(text, "Muted")
        lb.setFixedWidth(110)
        if w.maximumWidth() < 10000:   # fixed-width field: keep it next to its label
            return hrow(lb, w, None)
        return hrow(lb, w)

    # cards
    def _voice_card(self):
        c, lay = body(spacing=14)
        self.engine_seg = Segmented([("system", "Computer voice (free, offline)"), ("studio", "My studio API")])
        self.engine_seg.set(self.s.value("voice/engine", "system"))
        self.engine_seg.changed.connect(lambda k: (self.s.setValue("voice/engine", k), self._voice_vis(), self.changed.emit("voice")))
        lay.addWidget(self.engine_seg)
        self.voice_combo = QComboBox()
        self.voice_combo.currentTextChanged.connect(self._voice_pick)
        self.sys_row = QWidget()
        sr = QVBoxLayout(self.sys_row)
        sr.setContentsMargins(0, 0, 0, 0)
        sr.addLayout(self._field("System voice", self.voice_combo))
        sr.addWidget(label("Tip: install more natural voices in Windows Settings → Time & language → Speech.",
                           "Fine", wrap=True))
        lay.addWidget(self.sys_row)

        self.studio_box = QWidget()
        sb = QVBoxLayout(self.studio_box)
        sb.setContentsMargins(0, 0, 0, 0)
        sb.setSpacing(8)
        self.api_url = QLineEdit(self.s.value("voice/url", "http://localhost:8000"))
        self.api_path = QLineEdit(self.s.value("voice/path", "/v1/audio/speech"))
        self.api_key = QLineEdit(self.s.value("voice/key", ""))
        self.api_key.setEchoMode(QLineEdit.Password)
        self.api_key.setPlaceholderText("optional")
        self.api_voice = QLineEdit(self.s.value("voice/api_voice", "default"))
        for key, w in (("voice/url", self.api_url), ("voice/path", self.api_path), ("voice/key", self.api_key),
                       ("voice/api_voice", self.api_voice)):
            w.editingFinished.connect(lambda k=key, ww=w: (self.s.setValue(k, ww.text().strip()), self.changed.emit("voice")))
        sb.addLayout(self._field("Server URL", self.api_url))
        sb.addLayout(self._field("Endpoint", self.api_path))
        sb.addLayout(self._field("API key", self.api_key))
        sb.addLayout(self._field("Voice name", self.api_voice))
        sb.addWidget(label("Works with Chatterbox and other OpenAI-compatible TTS servers "
                           "(POST JSON {input, voice} → WAV audio).", "Fine", wrap=True))
        lay.addWidget(self.studio_box)
        test = QPushButton("Test voice")
        test.setCursor(Qt.PointingHandCursor)
        test.clicked.connect(self.testVoice)
        lay.addLayout(hrow(test, None))
        lay.addStretch(1)
        self._voice_vis()
        return c

    def _voice_vis(self):
        studio = self.s.value("voice/engine", "system") == "studio"
        self.studio_box.setVisible(studio)
        self.sys_row.setVisible(not studio)

    def set_voices(self, names: list[str], current: str):
        self.voice_combo.blockSignals(True)
        self.voice_combo.clear()
        self.voice_combo.addItems(names)
        self.voice_combo.setPlaceholderText("No system voices found")
        if current in names:
            self.voice_combo.setCurrentText(current)
        self.voice_combo.blockSignals(False)

    def _voice_pick(self, name):
        if name:
            self.s.setValue("voice/system_voice", name)
            self.changed.emit("voice")

    def _capture_card(self):
        c, lay = body(spacing=14)
        lay.addWidget(self._check("clip/images", "Read snips from the clipboard automatically", True, "capture",
                                  "Win + Shift + S, Snipping Tool, ShareX… any copied image is turned into text."))
        lay.addWidget(self._check("clip/text", "Also pick up copied text", False, "capture",
                                  "Off by default, so ordinary copy/paste doesn't replace what you're reading."))
        lay.addWidget(self._check("capture/autoread", "Start reading as soon as text arrives", True, "capture"))
        lay.addWidget(self._check("capture/reflow", "Tidy text (join broken lines && hyphenated words)", True, "capture"))
        lay.addWidget(self._check("capture/hide", "Hide this window while snipping", True, "capture"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["Replace what I'm reading", "Add to the end (next page)"])
        self.mode_combo.setCurrentIndex(1 if self.s.value("capture/mode", "replace") == "append" else 0)
        self.mode_combo.currentIndexChanged.connect(
            lambda i: (self.s.setValue("capture/mode", "append" if i else "replace"), self.changed.emit("capture")))
        lay.addLayout(self._field("New snips", self.mode_combo))
        self.ocr_combo = QComboBox()
        self.ocr_combo.addItems(["Automatic (best available)", "Windows OCR", "RapidOCR (bundled)"])
        idx = {"auto": 0, "windows": 1, "rapid": 2}.get(self.s.value("ocr/engine", "auto"), 0)
        self.ocr_combo.setCurrentIndex(idx)
        self.ocr_combo.currentIndexChanged.connect(
            lambda i: (self.s.setValue("ocr/engine", ["auto", "windows", "rapid"][i]), self.changed.emit("capture")))
        lay.addLayout(self._field("Text engine", self.ocr_combo))
        lay.addWidget(self._check("app/tray", "Keep running in the tray when closed", True, "capture",
                                  "So hotkeys and clipboard snips keep working in the background."))
        lay.addStretch(1)
        return c

    def _reading_card(self):
        c, lay = body(spacing=14)
        self.font_combo = QComboBox()
        families = set(QFontDatabase.families())
        preferred = ["Georgia", "Cambria", "Segoe UI", "Verdana", "Atkinson Hyperlegible", "Calibri", "Book Antiqua",
                     "Lexend", "OpenDyslexic", "Comic Sans MS", "Noto Serif", "DejaVu Serif", "DejaVu Sans"]
        opts = [f for f in preferred if f in families] or sorted(families)[:20]
        cur = self.s.value("read/font", "Georgia")
        if cur not in opts:
            opts.insert(0, cur)
        self.font_combo.addItems(opts)
        self.font_combo.setCurrentText(cur)
        self.font_combo.currentTextChanged.connect(lambda f: (self.s.setValue("read/font", f), self.changed.emit("reading")))
        lay.addLayout(self._field("Font", self.font_combo))
        for key, text, lo, hi, d, fmt in (
            ("read/size", "Text size", 12, 32, 18, lambda v: f"{v}pt"),
            ("read/line", "Line spacing", 120, 220, 165, lambda v: f"{v / 100:.2f}"),
            ("read/measure", "Line length", 45, 110, 72, lambda v: f"{v} ch"),
        ):
            r = SliderRow(text, lo, hi, int(self.s.value(key, d)), fmt, 100)
            r.valueChanged.connect(lambda v, k=key: (self.s.setValue(k, v), self.changed.emit("reading")))
            lay.addWidget(r)
        lay.addWidget(self._check("read/dim", "Fade words that have already been read", True, "reading"))
        lay.addWidget(self._check("audio/duck", "Lower the soundscape while the voice is reading", True, "audio"))
        lay.addStretch(1)
        return c

    def _hotkey_card(self):
        c, lay = body(spacing=14)
        lay.addWidget(label("These work even when Study Companion is minimised. "
                            "Use Ctrl, Alt, Shift or Win with a letter, number or F-key.", "Fine", wrap=True))
        self.hk_edits = {}
        for key, text, d in (("capture", "Snip & read", "Ctrl+Alt+S"), ("playpause", "Play / pause", "Ctrl+Alt+P"),
                             ("clipboard", "Read clipboard", "Ctrl+Alt+V"), ("mini", "Mini player", "Ctrl+Alt+M")):
            e = QLineEdit(self.s.value(f"hotkey/{key}", d))
            e.setFixedWidth(170)
            e.editingFinished.connect(lambda k=key, ww=e: (self.s.setValue(f"hotkey/{k}", ww.text().strip()), self.changed.emit("hotkeys")))
            self.hk_edits[key] = e
            lay.addLayout(self._field(text, e))
        self.hk_status = label("", "Fine", wrap=True)
        lay.addWidget(self.hk_status)
        lay.addWidget(rule())
        lay.addWidget(label("Inside the app", "H3"))
        lay.addWidget(label("Space  play / pause    ←/→  previous / next sentence    Ctrl+V  paste & read\n"
                            "Ctrl+E  edit text    Ctrl+M  mini player    Esc  stop", "Num", wrap=True))
        lay.addStretch(1)
        return c

    def _theme_card(self):
        c, lay = body(spacing=14)
        chips = QHBoxLayout()
        chips.setSpacing(20)
        self.theme_buttons = {}
        for name in PRESETS:
            b = QPushButton(name)
            b.setObjectName("SegBtn")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            sw = PRESETS[name]
            b.setIcon(self._swatch_icon(sw["bg"], sw["accent"]))
            b.clicked.connect(lambda _=False, n=name: self._pick_theme(n))
            self.theme_buttons[name] = b
            chips.addWidget(b)
        chips.addStretch(1)
        lay.addLayout(chips)
        lay.addWidget(label("Custom colours", "H3"))
        self.color_btns = {}
        row = QHBoxLayout()
        row.setSpacing(12)
        for key, text in (("accent", "Accent"), ("bg", "Desk"), ("surface", "Page"), ("text", "Ink")):
            b = QPushButton(text)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self._pick_color(k))
            self.color_btns[key] = b
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        reset = QPushButton("Reset colours")
        reset.setObjectName("Small")
        reset.setCursor(Qt.PointingHandCursor)
        reset.clicked.connect(self._reset_colors)
        lay.addLayout(hrow(reset, None))
        lay.addStretch(1)
        self._sync_theme_ui()
        return c

    def _swatch_icon(self, bg, accent):
        from PySide6.QtGui import QIcon, QPainter
        pm = QPixmap(28, 28)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setPen(QColor("#8a8478"))
        p.setBrush(QColor(bg))
        p.drawRect(2, 2, 23, 23)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(accent))
        p.drawRect(8, 8, 11, 11)
        p.end()
        return QIcon(pm)

    def _pick_theme(self, name):
        self.s.setValue("theme/name", name)
        for k in ("accent", "bg", "surface", "text"):
            self.s.remove(f"theme/custom_{k}")
        self._sync_theme_ui()
        self.changed.emit("theme")

    def _pick_color(self, key):
        from .theme import resolve
        cur = resolve(canonical(self.s.value("theme/name", DEFAULT_THEME)), self.custom_colors())[key]
        col = QColorDialog.getColor(QColor(cur), self, f"Choose {key} colour")
        if col.isValid():
            self.s.setValue(f"theme/custom_{key}", col.name())
            self._sync_theme_ui()
            self.changed.emit("theme")

    def _reset_colors(self):
        for k in ("accent", "bg", "surface", "text"):
            self.s.remove(f"theme/custom_{k}")
        self._sync_theme_ui()
        self.changed.emit("theme")

    def custom_colors(self) -> dict:
        return {k: self.s.value(f"theme/custom_{k}", "") for k in ("accent", "bg", "surface", "text")}

    def _sync_theme_ui(self):
        from .theme import resolve
        name = canonical(self.s.value("theme/name", DEFAULT_THEME))
        for n, b in self.theme_buttons.items():
            b.setChecked(n == name)
        p = resolve(name, self.custom_colors())
        for k, b in getattr(self, "color_btns", {}).items():
            b.setIcon(self._swatch_icon(p[k], p[k]))

    def _timer_card(self):
        c, lay = body(spacing=14)
        for key, text, d, hi in (("timer/focus", "Focus minutes", 25, 120), ("timer/short", "Short break", 5, 60),
                                 ("timer/long", "Long break", 15, 90), ("timer/long_every", "Long break every", 4, 12)):
            sp = QSpinBox()
            sp.setRange(1, hi)
            sp.setValue(int(self.s.value(key, d)))
            sp.setFixedWidth(90)
            sp.setSuffix(" sessions" if key.endswith("every") else " min")
            sp.valueChanged.connect(lambda v, k=key: (self.s.setValue(k, v), self.changed.emit("timer")))
            lay.addLayout(self._field(text, sp))
        lay.addWidget(self._check("timer/pause_reading", "Pause the voice when a break starts", True, "timer"))
        lay.addWidget(rule())
        lay.addWidget(label("About binaural beats", "H3"))
        lay.addWidget(label("Research on binaural beats is mixed. Treat them as a pleasant background aid rather "
                            "than a guarantee, keep the volume low, and don't use them while driving. If you have "
                            "epilepsy or a heart condition, check with your doctor first.", "Fine", wrap=True))
        lay.addStretch(1)
        return c
