"""Main window: top bar, reading desk with a docked player, sound drawer, mini player."""
from __future__ import annotations

import hashlib
import time
import uuid

from PySide6.QtCore import QByteArray, QPoint, QSettings, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QGuiApplication, QImage, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFileDialog, QFrame, QHBoxLayout, QLabel, QMainWindow,
                               QMenu, QPushButton, QScrollArea, QSizePolicy, QSlider, QStackedWidget,
                               QSystemTrayIcon, QVBoxLayout, QWidget)

from . import APP_NAME, icons
from .audio import SoundscapeEngine
from .brand import app_icon
from .capture import RegionCapture
from .ocr import OcrService
from .pages import SOURCE_LABEL, LibraryPage, SettingsPage
from .panels import SoundscapePanel, TimerPanel
from .platform_win import GlobalHotkeys, dark_title_bar
from .reader import ReaderView
from .speech import StudioVoice, SystemVoice
from .storage import Library
from .text import chunks, tokenize
from .theme import DEFAULT_THEME, canonical, resolve, stylesheet
from .widgets import HairSlider, Toast, hrow, label, rule, sheet

WELCOME = ("Welcome to Study Companion. Snip any text on your screen and I will read it aloud, "
           "highlighting each word as I go.\n\n"
           "Press Control Alt S from any app, or use Windows Shift S as usual. Snips are picked up from the "
           "clipboard automatically, so there is nothing to paste.\n\n"
           "Click any word to jump there. Open Sound in the top bar to play binaural beats and a calm "
           "ambience underneath while you study, and start the focus timer when you are ready.")


class MainWindow(QMainWindow):
    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        self.s = QSettings("StudyCompanion", "StudyCompanion")
        self.lib = Library()
        self.current_id: str | None = None
        self.palette_: dict = {}
        self._icon_buttons: list[tuple[QPushButton, str, int, str]] = []
        self._pending: dict[str, tuple[QImage | None, str]] = {}
        self._last_clip_sig = ""
        self._ignore_clip_until = 0.0
        self._was_visible_before_capture = True
        self._quitting = False
        self._mini = False
        self._pos_save = QTimer(self)
        self._pos_save.setSingleShot(True)
        self._pos_save.setInterval(1500)
        self._pos_save.timeout.connect(self._save_position)

        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(app_icon())
        self.setMinimumSize(980, 640)
        self.resize(1380, 880)

        # engines
        self.sound = SoundscapeEngine()
        self.ocr = OcrService()
        self.ocr.finished.connect(self._ocr_done)
        self.ocr.failed.connect(self._ocr_failed)
        self.ocr.busy.connect(self._ocr_busy)
        self.system_voice = SystemVoice()
        self.studio_voice = StudioVoice()
        for eng in (self.system_voice, self.studio_voice):
            eng.word.connect(self._on_word)
            eng.state.connect(self._on_voice_state)
            eng.error.connect(lambda m: self.toast.show_message(f"Voice: {m}", 4500))
        self.voice = self.system_voice
        self.capture = RegionCapture()
        self.capture.captured.connect(self._captured)
        self.capture.cancelled.connect(self._restore_after_capture)
        self.hotkeys = GlobalHotkeys()
        self.app.installNativeEventFilter(self.hotkeys.filter)
        self.hotkeys.triggered.connect(self._hotkey)

        # ui
        self.stack_modes = QStackedWidget()
        self.setCentralWidget(self.stack_modes)
        self.full = QWidget()
        self.full.setObjectName("Root")
        self.stack_modes.addWidget(self.full)
        self.mini = self._build_mini()
        self.stack_modes.addWidget(self.mini)
        v = QVBoxLayout(self.full)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        v.addWidget(self._build_topbar())
        v.addWidget(rule())
        h = QHBoxLayout()
        h.setSpacing(0)
        v.addLayout(h, 1)
        self.pages = QStackedWidget()
        h.addWidget(self.pages, 1)
        self.pages.addWidget(self._build_read_page())
        self.library_page = LibraryPage(self.lib)
        self.library_page.openEntry.connect(self.open_entry)
        self.pages.addWidget(self.library_page)
        self.settings_page = SettingsPage(self.s)
        self.settings_page.changed.connect(self._settings_changed)
        self.settings_page.testVoice.connect(self._test_voice)
        self.pages.addWidget(self.settings_page)
        h.addWidget(self._build_drawer())
        self._speed_changed(self.speed.value())
        self.toast = Toast(self.full)

        self._build_tray()
        self._shortcuts()
        self.apply_theme()
        self._apply_reading_settings()
        self._apply_voice_settings()
        self._apply_hotkeys()

        clip = QGuiApplication.clipboard()
        self._last_clip_sig = self._clip_signature()
        clip.dataChanged.connect(self._on_clipboard)

        geo = self.s.value("win/geometry")
        if isinstance(geo, QByteArray):
            self.restoreGeometry(geo)

        # content
        last = self.s.value("lib/last", "")
        if last and self.lib.get(last):
            self.open_entry(last, navigate=False)
        else:
            self._load_text(WELCOME, None)
        self.setAcceptDrops(True)
        self.ocr.warm_up()
        self.sound.prepare_textures()

    # ================================================================== building
    def _icon_btn(self, name: str, tip: str, size: int = 36, icon_size: int = 16, obj: str = "Square",
                  checkable=False, role: str = "ink") -> QPushButton:
        b = QPushButton()
        b.setObjectName(obj)
        b.setFixedSize(size, size)
        b.setIconSize(QSize(icon_size, icon_size))
        b.setToolTip(tip)
        b.setCheckable(checkable)
        b.setCursor(Qt.PointingHandCursor)
        self._icon_buttons.append((b, name, icon_size, role))
        return b

    def _build_topbar(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("TopBar")
        bar.setFixedHeight(52)
        h = QHBoxLayout(bar)
        h.setContentsMargins(28, 0, 28, 0)
        h.setSpacing(28)
        h.addWidget(label(APP_NAME, "Wordmark"))
        h.addSpacing(16)
        self.nav_group = QButtonGroup(self)
        self.nav: dict[str, QPushButton] = {}
        for i, (key, text) in enumerate((("read", "Read"), ("library", "Library"), ("settings", "Settings"))):
            b = QPushButton(text)
            b.setObjectName("Tab")
            b.setCheckable(True)
            b.setFixedHeight(52)
            b.setCursor(Qt.PointingHandCursor)
            self.nav_group.addButton(b)
            b.clicked.connect(lambda _=False, idx=i, k=key: self._go(idx, k))
            self.nav[key] = b
            h.addWidget(b)
        self.nav["read"].setChecked(True)
        h.addStretch(1)
        self.btn_sound = QPushButton("Sound")
        self.btn_sound.setCheckable(True)
        self.btn_sound.setToolTip("Focus modes, binaural beats, ambience and the focus timer")
        self.btn_capture = QPushButton("Snip")
        self.btn_capture.clicked.connect(self.start_capture)
        self.btn_mini = QPushButton("Mini player")
        self.btn_mini.setToolTip("A small player that stays on top (Ctrl+M)")
        self.btn_mini.clicked.connect(self.toggle_mini)
        for b in (self.btn_sound, self.btn_capture, self.btn_mini):
            b.setObjectName("TextAction")
            b.setCursor(Qt.PointingHandCursor)
            h.addWidget(b)
        return bar

    def _build_drawer(self) -> QWidget:
        self.drawer = QScrollArea()
        self.drawer.setObjectName("Drawer")
        self.drawer.setWidgetResizable(True)
        self.drawer.setFixedWidth(392)
        self.drawer.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        v = QVBoxLayout(inner)
        v.setContentsMargins(28, 22, 24, 28)
        v.setSpacing(0)
        close = QPushButton("Close")
        close.setObjectName("Small")
        close.setCursor(Qt.PointingHandCursor)
        close.clicked.connect(lambda: self.btn_sound.setChecked(False))
        v.addLayout(hrow(label("Sound", "H2"), None, close))
        v.addSpacing(16)
        self.sound_panel = SoundscapePanel(self.sound, self.s)
        v.addWidget(self.sound_panel)
        v.addSpacing(20)
        self.timer_panel = TimerPanel(self.s)
        self.timer_panel.phaseChanged.connect(self._timer_phase)
        self.timer_panel.phaseCompleted.connect(self._timer_completed)
        v.addWidget(self.timer_panel)
        v.addStretch(1)
        self.drawer.setWidget(inner)
        self.drawer.setVisible(False)
        self.btn_sound.toggled.connect(self.drawer.setVisible)
        return self.drawer

    def _go(self, idx: int, key: str):
        if self.reader.editing:
            self._toggle_edit(False)
        self.pages.setCurrentIndex(idx)
        self.nav[key].setChecked(True)
        if key == "library":
            self.library_page.refresh()

    def _build_read_page(self) -> QWidget:
        page = QWidget()
        pv = QVBoxLayout(page)
        pv.setContentsMargins(0, 0, 0, 0)
        pv.setSpacing(0)
        col, sh = sheet(920)

        # ---------------------------------------------------- title and one quiet line of metadata
        self.head = QWidget()
        hv = QVBoxLayout(self.head)
        hv.setContentsMargins(64, 40, 64, 4)
        hv.setSpacing(8)
        self.title = label("Study Companion", "H1")
        self.title.setMinimumWidth(120)
        self.title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        hv.addWidget(self.title)
        meta = QHBoxLayout()
        meta.setSpacing(2)
        self.eyebrow = label("", "Eyebrow")
        meta.addWidget(self.eyebrow, 1)
        self.btn_paste = self._tool("Paste", "Paste and read (Ctrl+V)")
        self.btn_paste.clicked.connect(self.read_clipboard)
        self.btn_open = self._tool("Open image", "Open an image file (Ctrl+O)")
        self.btn_open.clicked.connect(self.open_image)
        self.btn_edit = self._tool("Edit", "Edit the text (Ctrl+E)", checkable=True)
        self.btn_edit.toggled.connect(self._toggle_edit)
        self.btn_more = self._tool("More", "New page, copy, rename, tidy")
        self.btn_more.clicked.connect(self._more_menu)
        for b in (self.btn_paste, self.btn_open, self.btn_edit, self.btn_more):
            meta.addWidget(b)
        hv.addLayout(meta)
        sh.addWidget(self.head)
        self.reader = ReaderView()
        self.reader.wordClicked.connect(self._jump)
        self.reader.textEdited.connect(self._text_edited)
        self.reader.sideChanged.connect(lambda side: self.head.layout().setContentsMargins(side + 4, 40, side + 4, 4))
        sh.addWidget(self.reader, 1)
        pv.addWidget(col, 1)
        pv.addWidget(rule())

        # ---------------------------------------------------- player docked at the bottom
        bar = QFrame()
        bar.setObjectName("Player")
        pl = QHBoxLayout(bar)
        pl.setContentsMargins(28, 12, 28, 12)
        pl.setSpacing(6)
        self.btn_restart = self._icon_btn("restart", "Start over", 36, 16)
        self.btn_restart.clicked.connect(lambda: self._jump(0))
        self.btn_back = self._icon_btn("back", "Previous sentence (Left)", 36, 16)
        self.btn_back.clicked.connect(lambda: self._skip(-1))
        self.btn_play = QPushButton()
        self.btn_play.setObjectName("PlayButton")
        self.btn_play.setFixedSize(44, 36)
        self.btn_play.setIconSize(QSize(18, 18))
        self.btn_play.setCursor(Qt.PointingHandCursor)
        self.btn_play.setToolTip("Play or pause (Space)")
        self.btn_play.clicked.connect(self.toggle_play)
        self.btn_fwd = self._icon_btn("forward", "Next sentence (Right)", 36, 16)
        self.btn_fwd.clicked.connect(lambda: self._skip(1))
        for b in (self.btn_restart, self.btn_back, self.btn_play, self.btn_fwd):
            pl.addWidget(b)
        pl.addSpacing(18)
        prog_col = QVBoxLayout()
        prog_col.setSpacing(2)
        self.progress = HairSlider(accent=True, ticks=False)
        self.progress.setObjectName("Scrubber")
        self.progress.setRange(0, 0)
        self.progress.setCursor(Qt.PointingHandCursor)
        self.progress.sliderReleased.connect(lambda: self._jump(self.progress.value()))
        prog_col.addWidget(self.progress)
        line = QHBoxLayout()
        self.prog_label = label("", "Num")
        self.status = label("Ready", "Status")
        line.addWidget(self.prog_label)
        line.addStretch(1)
        line.addWidget(self.status)
        prog_col.addLayout(line)
        pl.addLayout(prog_col, 1)
        pl.addSpacing(18)
        # the slider is the model for speed (50-250); the text button is the control
        self.speed = HairSlider()
        self.speed.setRange(50, 250)
        self.speed.setValue(int(self.s.value("read/speed", 100)))
        self.speed.valueChanged.connect(self._speed_changed)
        self.speed_label = QPushButton()
        self.speed_label.setCursor(Qt.PointingHandCursor)
        self.speed_label.setToolTip("Reading speed")
        self.speed_label.clicked.connect(self._speed_menu)
        pl.addWidget(self.speed_label)
        pv.addWidget(bar)
        return page

    def _tool(self, text: str, tip: str, checkable: bool = False) -> QPushButton:
        b = QPushButton(text)
        b.setObjectName("Small")
        b.setToolTip(tip)
        b.setCheckable(checkable)
        b.setCursor(Qt.PointingHandCursor)
        return b

    def _speed_menu(self):
        m = QMenu(self)
        for v in (50, 75, 100, 125, 150, 175, 200, 250):
            m.addAction(f"{v / 100:.2f}×", lambda v=v: self.speed.setValue(v))
        m.exec(self.speed_label.mapToGlobal(QPoint(0, 0)) - QPoint(0, m.sizeHint().height()))

    def _build_mini(self) -> QWidget:
        w = QWidget()
        w.setObjectName("Root")
        v = QVBoxLayout(w)
        v.setContentsMargins(14, 12, 14, 12)
        v.setSpacing(8)
        self.mini_text = QLabel("")
        self.mini_text.setWordWrap(True)
        self.mini_text.setTextFormat(Qt.RichText)
        self.mini_text.setMinimumHeight(54)
        self.mini_text.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        v.addWidget(self.mini_text, 1)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.mini_play = QPushButton()
        self.mini_play.setObjectName("PlayButton")
        self.mini_play.setFixedSize(44, 34)
        self.mini_play.setIconSize(QSize(16, 16))
        self.mini_play.clicked.connect(self.toggle_play)
        mb = self._icon_btn("back", "Previous sentence", 34, 14)
        mb.clicked.connect(lambda: self._skip(-1))
        mf = self._icon_btn("forward", "Next sentence", 34, 14)
        mf.clicked.connect(lambda: self._skip(1))
        mc = self._icon_btn("capture", "Snip text", 34, 15)
        mc.clicked.connect(self.start_capture)
        self.mini_sound = self._icon_btn("headphones", "Soundscape on/off", 34, 15, checkable=True)
        self.mini_sound.clicked.connect(self._mini_sound_toggle)
        self.mini_prog = label("", "Num")
        exp = self._icon_btn("expand", "Back to full window", 34, 14)
        exp.clicked.connect(self.toggle_mini)
        for b in (self.mini_play, mb, mf, mc, self.mini_sound):
            row.addWidget(b)
        row.addStretch(1)
        row.addWidget(self.mini_prog)
        row.addWidget(exp)
        v.addLayout(row)
        return w

    def _build_tray(self):
        self.tray = QSystemTrayIcon(app_icon(), self)
        self.tray.setToolTip(APP_NAME)
        m = QMenu()
        for text, fn in (("Snip && read text", self.start_capture), ("Read clipboard", self.read_clipboard),
                         ("Play / pause", self.toggle_play), (None, None), ("Show window", self.show_window),
                         ("Mini player", self.toggle_mini), (None, None), ("Quit", self.quit)):
            if text is None:
                m.addSeparator()
            else:
                a = QAction(text, m)
                a.triggered.connect(fn)
                m.addAction(a)
        self.tray.setContextMenu(m)
        self.tray.activated.connect(lambda r: self.show_window() if r == QSystemTrayIcon.Trigger else None)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()

    def _shortcuts(self):
        def sc(seq, fn, ctx=Qt.WindowShortcut):
            s = QShortcut(QKeySequence(seq), self)
            s.setContext(ctx)
            s.activated.connect(fn)
        sc("Space", lambda: None if self.reader.editing or self._typing() else self.toggle_play())
        sc("Left", lambda: None if self.reader.editing or self._typing() else self._skip(-1))
        sc("Right", lambda: None if self.reader.editing or self._typing() else self._skip(1))
        sc("Ctrl+V", lambda: None if self.reader.editing or self._typing() else self.read_clipboard())
        sc("Ctrl+E", lambda: self.btn_edit.toggle())
        sc("Ctrl+M", self.toggle_mini)
        sc("Ctrl+Shift+S", self.start_capture)
        sc("Ctrl+O", self.open_image)
        sc("Escape", lambda: self.btn_edit.setChecked(False) if self.reader.editing else self.voice.stop())

    def _typing(self) -> bool:
        from PySide6.QtWidgets import QAbstractSpinBox, QComboBox, QLineEdit
        return isinstance(QApplication.focusWidget(), (QLineEdit, QAbstractSpinBox, QComboBox))

    # ================================================================== theme / settings
    def apply_theme(self):
        name = canonical(self.s.value("theme/name", DEFAULT_THEME))
        p = resolve(name, self.settings_page.custom_colors())
        self.palette_ = p
        self.app.setStyleSheet(stylesheet(p))
        for b, ic, sz, role in self._icon_buttons:
            col = {"muted": p["muted"], "ink": p["text"], "accent": p["accent"], "on_accent": p["on_accent"]}[role]
            b.setIcon(icons.icon(ic, col, sz, active=p["accent"] if b.isCheckable() else None))
        self.reader.set_colors(p["text"], p["spoken"], p["mark"], p["on_mark"])
        self.library_page.set_colors(p)
        self._update_play_icon()
        dark_title_bar(self, not (QColorLight(p["bg"])))
        self._update_mini_text()

    def _apply_reading_settings(self):
        self.reader.set_font(self.s.value("read/font", "Georgia"), int(self.s.value("read/size", 18)))
        self.reader.set_line_height(int(self.s.value("read/line", 165)))
        self.reader.set_measure(int(self.s.value("read/measure", 72)))
        self.reader.dim_spoken = self.s.value("read/dim", True, type=bool)
        self.reader.highlight(self.reader.current)

    def _apply_voice_settings(self):
        names = [v.name() for v in self.system_voice.voices()]
        want = self.s.value("voice/system_voice", "")
        if want and want in names and want != self.system_voice.voice_name():
            self.system_voice.set_voice_name(want)
        self.settings_page.set_voices(names, self.system_voice.voice_name())
        self.studio_voice.configure(self.s.value("voice/url", "http://localhost:8000"), self.s.value("voice/key", ""),
                                    self.s.value("voice/path", "/v1/audio/speech"), self.s.value("voice/api_voice", "default"))
        new = self.studio_voice if self.s.value("voice/engine", "system") == "studio" else self.system_voice
        if new is not self.voice:
            pos = self.voice.current
            self.voice.stop()
            self.voice = new
            self.voice.load(self.reader.reading_text(), self.reader.tokens)
            self.voice.current = pos
        self.voice.speed = self.speed.value() / 100
        self._update_eyebrow()

    def _apply_hotkeys(self):
        b = {k: self.s.value(f"hotkey/{k}", d) for k, d in (("capture", "Ctrl+Alt+S"), ("playpause", "Ctrl+Alt+P"),
                                                             ("clipboard", "Ctrl+Alt+V"), ("mini", "Ctrl+Alt+M"))}
        self.hotkeys.register(b)
        if self.hotkeys.failed:
            self.settings_page.hk_status.setText("Couldn't register: " + ", ".join(self.hotkeys.failed) +
                                                 " (invalid, or already used by another app).")
        else:
            import sys
            self.settings_page.hk_status.setText("All shortcuts active." if sys.platform == "win32"
                                                 else "Global shortcuts are available on Windows.")
        self.btn_capture.setToolTip(f"Snip text from the screen ({b['capture']})")

    def _settings_changed(self, group: str):
        if group == "theme":
            self.apply_theme()
        elif group == "reading":
            self._apply_reading_settings()
        elif group == "voice":
            self._apply_voice_settings()
        elif group == "hotkeys":
            self._apply_hotkeys()
        elif group == "timer":
            self.timer_panel.durations_changed()
        elif group == "audio":
            self._on_voice_state("playing" if self.voice.is_playing() else "stopped")

    # ================================================================== content
    def _load_text(self, text: str, entry_id: str | None, position: int = 0):
        self.voice.stop()
        self.current_id = entry_id
        self.reader.set_reading_text(text)
        self.voice.load(self.reader.reading_text(), self.reader.tokens)
        n = len(self.reader.tokens)
        self.progress.setRange(0, max(0, n - 1))
        pos = min(position, max(0, n - 1))
        self.voice.current = pos
        if pos > 0:
            self.reader.highlight(pos)
        self._update_progress(pos)
        e = self.lib.get(entry_id) if entry_id else None
        self.title.setText(e.display_title if e else "Welcome")
        self.title.setToolTip(e.display_title if e else "")
        self.s.setValue("lib/last", entry_id or "")
        self._update_eyebrow()
        self._update_mini_text()

    def _update_eyebrow(self):
        e = self.lib.get(self.current_id) if self.current_id else None
        n = len(self.reader.tokens)
        src = SOURCE_LABEL.get(e.source, "") if e else "Getting started"
        voice = "studio voice" if self.voice is self.studio_voice else "computer voice"
        mins = max(1, round(n / (2.9 * 60 * (self.speed.value() / 100)))) if n else 0
        self.eyebrow.setText(f"{src}  ·  {n} words  ·  about {mins} min  ·  {voice}")

    def open_entry(self, eid: str, navigate: bool = True):
        e = self.lib.get(eid)
        if not e:
            return
        self._load_text(e.text, e.id, e.position)
        if navigate:
            self._go(0, "read")

    def ingest_text(self, text: str, source: str, image: QImage | None = None):
        text = text.strip()
        if not text:
            self.toast.show_message("No readable text found in that snip.")
            return
        append = self.s.value("capture/mode", "replace") == "append" and self.current_id and source in ("capture", "clipboard", "file")
        if append and self.lib.get(self.current_id):
            e = self.lib.get(self.current_id)
            start = len(self.reader.tokens)
            new_text = e.text.rstrip() + "\n\n" + text
            self.lib.update(e.id, text=new_text)
            was_playing = self.voice.is_playing()
            cur = self.voice.current
            self._load_text(new_text, e.id, cur)
            self.toast.show_message(f"Added {len(text.split())} words to the end.")
            if was_playing:
                self.voice.play_from(cur)
            elif self.s.value("capture/autoread", True, type=bool):
                self.voice.play_from(start)
        else:
            e = self.lib.add(text, source, image)
            self._load_text(text, e.id)
            self.toast.show_message(f"Got {e.words} words, {'reading now' if self.s.value('capture/autoread', True, type=bool) else 'ready to read'}.")
            if self.s.value("capture/autoread", True, type=bool):
                self.voice.play_from(0)
        if self.pages.currentIndex() != 0:
            self._go(0, "read")

    def ingest_image(self, img: QImage, source: str):
        if img.isNull():
            return
        tag = uuid.uuid4().hex
        self._pending[tag] = (img, source)
        self.ocr.recognize(img, self.s.value("ocr/engine", "auto"), self.s.value("capture/reflow", True, type=bool), tag)

    def _ocr_done(self, text: str, used: str, tag: str):
        img, source = self._pending.pop(tag, (None, "capture"))
        self.ingest_text(text, source, img)

    def _ocr_failed(self, msg: str, tag: str):
        self._pending.pop(tag, None)
        self.toast.show_message(f"Couldn't read that image: {msg}", 5000)

    def _ocr_busy(self, busy: bool):
        self.status.setText("Reading text from image…" if busy else "Ready")
        self.status.setProperty("state", "busy" if busy else "")
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        if busy and self._mini:
            self.mini_text.setText(f"<span style='color:{self.palette_['muted']}'>Reading text from image…</span>")

    def _toggle_edit(self, on: bool):
        if self.btn_edit.isChecked() != on:
            self.btn_edit.setChecked(on)
            return
        if on:
            self.voice.stop()
            self.reader.set_editing(True)
            self.status.setText("Editing · Ctrl+E to finish")
        else:
            self.reader.set_editing(False)
            text = self.reader.reading_text().strip()
            if self.current_id and self.lib.get(self.current_id):
                if text != self.lib.get(self.current_id).text:
                    self.lib.update(self.current_id, text=text, position=0)
            elif text and text != WELCOME:
                e = self.lib.add(text, "typed")
                self.current_id = e.id
            self._load_text(text, self.current_id, 0 if self.voice.current >= len(tokenize(text)) else self.voice.current)
            self.status.setText("Ready")

    def _text_edited(self):
        pass

    def _more_menu(self):
        m = QMenu(self)
        m.addAction("New blank page (type or paste)", self._new_blank)
        m.addAction("Copy text", lambda: self._copy_text())
        m.addAction("Rename…", self._rename)
        m.addSeparator()
        m.addAction("Tidy line breaks now", self._tidy_now)
        m.exec(self.btn_more.mapToGlobal(self.btn_more.rect().bottomLeft()))

    def _new_blank(self):
        self.current_id = None
        self._load_text("", None)
        self.title.setText("New page")
        self.btn_edit.setChecked(True)

    def _copy_text(self):
        self._ignore_clip_until = time.time() + 1.0
        QGuiApplication.clipboard().setText(self.reader.reading_text())
        self.toast.show_message("Text copied.")

    def _rename(self):
        from PySide6.QtWidgets import QInputDialog
        if not self.current_id:
            return
        e = self.lib.get(self.current_id)
        t, ok = QInputDialog.getText(self, "Rename", "Title", text=e.display_title)
        if ok:
            self.lib.update(e.id, title=t.strip())
            self.title.setText(self.lib.get(e.id).display_title)

    def _tidy_now(self):
        from .text import reflow
        t = reflow(self.reader.reading_text())
        if self.current_id:
            self.lib.update(self.current_id, text=t)
        self._load_text(t, self.current_id)

    # ================================================================== capture & clipboard
    def start_capture(self):
        self.voice.pause() if self.voice.is_playing() else None
        self._was_visible_before_capture = self.isVisible() and not self.isMinimized()
        if self.s.value("capture/hide", True, type=bool) and self._was_visible_before_capture:
            self.hide()
            QTimer.singleShot(230, self.capture.start)
        else:
            self.capture.start()

    def _captured(self, img: QImage):
        self._restore_after_capture()
        self.ingest_image(img, "capture")

    def _restore_after_capture(self):
        if self._was_visible_before_capture and not self.isVisible():
            self.show()
            self.raise_()

    def _clip_signature(self) -> str:
        md = QGuiApplication.clipboard().mimeData()
        if md is None:
            return ""
        if md.hasImage():
            img = QGuiApplication.clipboard().image()
            if img.isNull():
                return ""
            small = img.scaled(32, 32).convertToFormat(QImage.Format_RGB888)
            return f"img:{img.width()}x{img.height()}:" + hashlib.md5(bytes(small.constBits())).hexdigest()
        if md.hasText():
            return "txt:" + hashlib.md5(md.text().encode("utf-8", "ignore")).hexdigest()
        return ""

    def _on_clipboard(self):
        # Clipboards often fire several times per copy; debounce slightly.
        QTimer.singleShot(120, self._handle_clipboard)

    def _handle_clipboard(self):
        if time.time() < self._ignore_clip_until:
            self._last_clip_sig = self._clip_signature()
            return
        sig = self._clip_signature()
        if not sig or sig == self._last_clip_sig:
            return
        self._last_clip_sig = sig
        clip = QGuiApplication.clipboard()
        if sig.startswith("img:") and self.s.value("clip/images", True, type=bool):
            self.toast.show_message("Snip detected, reading the text…")
            self.ingest_image(clip.image(), "clipboard")
        elif sig.startswith("txt:") and self.s.value("clip/text", False, type=bool):
            self.ingest_text(clip.text(), "clipboard")

    def read_clipboard(self):
        clip = QGuiApplication.clipboard()
        md = clip.mimeData()
        self._last_clip_sig = self._clip_signature()
        if md and md.hasImage() and not clip.image().isNull():
            self.ingest_image(clip.image(), "clipboard")
        elif md and md.hasText() and md.text().strip():
            self.ingest_text(md.text(), "paste")
        else:
            self.toast.show_message("The clipboard has no text or image yet.")

    def open_image(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open image", "", "Images (*.png *.jpg *.jpeg *.bmp *.webp *.tif *.tiff)")
        if path:
            self.ingest_image(QImage(path), "file")

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() or e.mimeData().hasImage() or e.mimeData().hasText():
            e.acceptProposedAction()

    def dropEvent(self, e):
        md = e.mimeData()
        if md.hasImage():
            self.ingest_image(QImage(md.imageData()), "file")
        elif md.hasUrls():
            for u in md.urls():
                img = QImage(u.toLocalFile())
                if not img.isNull():
                    self.ingest_image(img, "file")
                elif u.toLocalFile().lower().endswith((".txt", ".md")):
                    with open(u.toLocalFile(), encoding="utf-8", errors="ignore") as f:
                        self.ingest_text(f.read(), "paste")
        elif md.hasText():
            self.ingest_text(md.text(), "paste")

    # ================================================================== playback
    def toggle_play(self):
        if self.reader.editing:
            self.btn_edit.setChecked(False)
        if self.voice.is_playing():
            self.voice.pause()
        else:
            n = len(self.reader.tokens)
            start = self.voice.current if 0 <= self.voice.current < n - 1 else 0
            self.voice.play_from(start)

    def _jump(self, idx: int):
        if self.reader.editing:
            return
        self.voice.current = idx
        self.reader.highlight(idx)
        self._update_progress(idx)
        self.voice.play_from(idx)

    def _skip(self, direction: int):
        toks = self.reader.tokens
        if not toks:
            return
        ranges = chunks(toks, 0, 10_000)  # sentences
        cur = max(0, self.voice.current)
        k = next((i for i, (a, b) in enumerate(ranges) if a <= cur <= b), 0)
        if direction < 0:
            a = ranges[k][0]
            target = ranges[max(0, k - 1)][0] if cur - a < 3 else a
        else:
            target = ranges[min(len(ranges) - 1, k + 1)][0]
        if self.voice.is_playing():
            self._jump(target)
        else:
            self.voice.current = target
            self.reader.highlight(target)
            self._update_progress(target)

    def _speed_changed(self, v):
        self.speed_label.setText(f"Speed {v / 100:.2f}×")
        self.s.setValue("read/speed", v)
        if not self.speed.isSliderDown():
            self.voice.set_speed(v / 100)
        else:
            self.voice.speed = v / 100 if not self.voice.is_playing() else self.voice.speed
        self._update_eyebrow()
        self._update_progress(max(0, self.voice.current))

    def _on_word(self, idx: int):
        self.reader.highlight(idx)
        self._update_progress(idx)
        self._update_mini_text()
        self._pos_save.start()

    def _update_progress(self, idx: int):
        n = len(self.reader.tokens)
        if not self.progress.isSliderDown():
            self.progress.setValue(idx)
        left = max(0, n - idx)
        secs = int(left / (2.9 * self.speed.value() / 100)) if n else 0
        self.prog_label.setText(f"{min(idx + 1, n)} of {n} words  ·  {secs // 60}:{secs % 60:02d} left" if n else "No text yet")
        self.mini_prog.setText(f"{int(100 * idx / max(1, n - 1))}%" if n else "")

    def _save_position(self):
        if self.current_id:
            self.lib.update(self.current_id, position=max(0, self.voice.current))

    def _on_voice_state(self, st: str):
        playing = st in ("playing", "loading")
        self._update_play_icon(playing)
        duck = playing and self.s.value("audio/duck", True, type=bool)
        self.sound.set_duck(duck)
        if st == "loading":
            self.status.setText("Generating voice…")
        elif self.status.text() == "Generating voice…":
            self.status.setText("Ready")
        if st in ("stopped", "paused"):
            self._save_position()

    def _update_play_icon(self, playing: bool | None = None):
        if playing is None:
            playing = self.voice.is_playing() if hasattr(self, "voice") else False
        col = self.palette_.get("on_accent", "#fff")
        ic = icons.icon("pause" if playing else "play", col, 18)
        self.btn_play.setIcon(ic)
        self.mini_play.setIcon(ic)

    def _test_voice(self):
        self.voice.stop()
        sample = "This is how I will sound while reading your notes. Adjust the speed with the slider below."
        toks = tokenize(sample)
        self.voice.load(sample, toks)
        self.voice.play_from(0)
        # restore real text after the test
        def restore():
            if not self.voice.is_playing():
                self.voice.load(self.reader.reading_text(), self.reader.tokens)
                return
            QTimer.singleShot(500, restore)
        QTimer.singleShot(1500, restore)

    # ================================================================== timer
    def _timer_phase(self, phase: str, running: bool):
        if self.timer_panel.with_sound.isChecked():
            if phase == "focus" and running and not self.sound_panel.is_active():
                last = self.s.value("mode/last", "calm")
                if last in self.sound_panel.mode_cards:
                    self.sound_panel.mode_cards[last].setChecked(True)
                    self.sound_panel.apply_mode(last)
                else:
                    self.sound_panel.start_all()

    def _timer_completed(self, finished: str, nxt: str):
        self.sound.play_chime()
        msg = "Focus session done. Time for a break." if finished == "focus" else "Break's over. Ready to focus?"
        self.toast.show_message(msg, 6000)
        if self.tray.isVisible() and (not self.isActiveWindow()):
            self.tray.showMessage(APP_NAME, msg, app_icon(), 6000)
        if finished == "focus":
            if self.s.value("timer/pause_reading", True, type=bool) and self.voice.is_playing():
                self.voice.pause()
            if self.timer_panel.with_sound.isChecked():
                self.sound_panel.bin_toggle.setChecked(False)

    # ================================================================== mini player
    def toggle_mini(self):
        if not self._mini:
            self.s.setValue("win/geometry", self.saveGeometry())
            self._mini = True
            self.stack_modes.setCurrentIndex(1)
            self.setMinimumSize(360, 130)
            self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
            g = self.s.value("win/mini_geometry")
            self.show()
            if isinstance(g, QByteArray):
                self.restoreGeometry(g)
            else:
                scr = self.screen().availableGeometry()
                self.setGeometry(scr.right() - 500, scr.bottom() - 200, 480, 168)
            self.mini_sound.setChecked(self.sound_panel.is_active())
            self._update_mini_text()
        else:
            self.s.setValue("win/mini_geometry", self.saveGeometry())
            self._mini = False
            self.setWindowFlag(Qt.WindowStaysOnTopHint, False)
            self.stack_modes.setCurrentIndex(0)
            self.setMinimumSize(980, 640)
            self.show()
            g = self.s.value("win/geometry")
            if isinstance(g, QByteArray):
                self.restoreGeometry(g)
            else:
                self.resize(1380, 880)
        dark_title_bar(self, not QColorLight(self.palette_.get("bg", "#000")))

    def _mini_sound_toggle(self):
        if self.sound_panel.is_active():
            self.sound_panel.stop_all()
        else:
            last = self.s.value("mode/last", "calm")
            self.sound_panel.mode_cards[last].setChecked(True)
            self.sound_panel.apply_mode(last)
        self.mini_sound.setChecked(self.sound_panel.is_active())

    def _update_mini_text(self):
        if not self._mini or not self.palette_:
            return
        toks = self.reader.tokens
        if not toks:
            self.mini_text.setText(f"<span style='color:{self.palette_['muted']}'>Snip some text to start reading.</span>")
            return
        cur = max(0, min(self.voice.current, len(toks) - 1))
        a = max(0, cur - 7)
        b = min(len(toks), cur + 10)
        from html import escape
        parts = []
        for i in range(a, b):
            w = escape(toks[i].text)
            if i == cur:
                parts.append(f"<span style='background:{self.palette_['mark']};color:{self.palette_['on_mark']};'>&nbsp;{w}&nbsp;</span>")
            elif i < cur:
                parts.append(f"<span style='color:{self.palette_['muted']}'>{w}</span>")
            else:
                parts.append(w)
        size = 17
        self.mini_text.setText(f"<div style='font-family:Georgia,serif;font-size:{size}px;line-height:150%'>"
                               + " ".join(parts) + "</div>")

    # ================================================================== hotkeys / window
    def _hotkey(self, name: str):
        if name == "capture":
            self.start_capture()
        elif name == "playpause":
            self.toggle_play()
        elif name == "clipboard":
            self.read_clipboard()
        elif name == "mini":
            if not self.isVisible():
                self.show_window()
            self.toggle_mini()

    def show_window(self):
        self.show()
        if self.isMinimized():
            self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, e):
        if not self._quitting and self.s.value("app/tray", True, type=bool) and self.tray.isVisible():
            e.ignore()
            self.hide()
            if not self.s.value("app/tray_hint_shown", False, type=bool):
                self.tray.showMessage(APP_NAME, "Still running in the tray, so your snip hotkey keeps working.",
                                      app_icon(), 4000)
                self.s.setValue("app/tray_hint_shown", True)
            return
        self._shutdown()
        e.accept()
        QApplication.quit()

    def quit(self):
        self._quitting = True
        self._shutdown()
        QApplication.quit()

    def _shutdown(self):
        if not self._mini:
            self.s.setValue("win/geometry", self.saveGeometry())
        self._save_position()
        self.voice.stop()
        self.hotkeys.unregister_all()
        self.sound.shutdown()
        self.tray.hide()


def QColorLight(c: str) -> bool:
    from .theme import is_light
    return is_light(c)
