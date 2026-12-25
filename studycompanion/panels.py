"""Right-hand side panels: focus modes, binaural beats, ambience and the focus timer."""
from __future__ import annotations

import math

from PySide6.QtCore import QSettings, Qt, QTimer, Signal
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QGridLayout, QHBoxLayout, QPushButton,
                               QVBoxLayout, QWidget)

from .audio import AMBIENTS, BANDS, SoundscapeEngine, band_for
from .widgets import PresetCard, Ring, Segmented, SliderRow, Visualizer, card, hrow, label

HZ_MIN, HZ_MAX = 1.0, 45.0

FOCUS_MODES = [
    # key, title, subtitle, beat Hz, ambient
    ("deep", "Deep Focus", "β 16 Hz · brown", 16.0, "brown"),
    ("calm", "Calm Study", "α 10 Hz · rain", 10.0, "rain"),
    ("review", "Review", "α 8.5 Hz · pad", 8.5, "pad"),
    ("flow", "Creative Flow", "θ 6 Hz · stream", 6.0, "stream"),
    ("unwind", "Unwind", "θ 5 Hz · ocean", 5.0, "ocean"),
    ("sleep", "Sleep Prep", "δ 2.5 Hz · pink", 2.5, "pink"),
]


def hz_to_slider(hz: float) -> int:
    return int(round(1000 * math.log(hz / HZ_MIN) / math.log(HZ_MAX / HZ_MIN)))


def slider_to_hz(v: int) -> float:
    return HZ_MIN * (HZ_MAX / HZ_MIN) ** (v / 1000)


class SoundscapePanel(QWidget):
    activeChanged = Signal(bool)

    def __init__(self, engine: SoundscapeEngine, settings: QSettings):
        super().__init__()
        self.engine = engine
        self.s = settings
        self._applying = False
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)

        # ------------------------------------------------ focus modes
        c, lay = card()
        head = hrow(label("Focus modes", "H3"), None, spacing=6)
        lay.addLayout(head)
        lay.addWidget(label("One click sets the beat and the ambience together. Click again to stop.", "Fine", wrap=True))
        self.viz = Visualizer()
        lay.addWidget(self.viz)
        grid = QGridLayout()
        grid.setSpacing(8)
        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(False)
        self.mode_cards: dict[str, PresetCard] = {}
        for i, (key, title, sub, _hz, _amb) in enumerate(FOCUS_MODES):
            pc = PresetCard(title, sub)
            pc.clicked.connect(lambda _=False, k=key: self.apply_mode(k))
            self.mode_cards[key] = pc
            grid.addWidget(pc, i // 2, i % 2)
        lay.addLayout(grid)
        root.addWidget(c)

        # ------------------------------------------------ binaural
        c, lay = card()
        self.bin_toggle = QPushButton("Off")
        self.bin_toggle.setObjectName("Toggle")
        self.bin_toggle.setCheckable(True)
        self.bin_toggle.setCursor(Qt.PointingHandCursor)
        self.bin_toggle.toggled.connect(self._bin_toggled)
        lay.addLayout(hrow(label("Binaural beats", "H3"), None, self.bin_toggle))
        lay.addWidget(label("Use headphones: each ear gets a slightly different tone.", "Fine", wrap=True))
        bands = QGridLayout()
        bands.setSpacing(6)
        self.band_group = QButtonGroup(self)
        self.band_cards: dict[str, PresetCard] = {}
        for i, (key, name, _sub, (lo, hi), default, _d) in enumerate(BANDS):
            pc = PresetCard(name, "", f"{lo:g}–{hi:g}")
            pc.setMinimumHeight(48)
            self.band_group.addButton(pc)
            pc.clicked.connect(lambda _=False, hz=default: self.set_beat(hz, user=True))
            self.band_cards[key] = pc
            bands.addWidget(pc, 0, i)
        lay.addLayout(bands)

        readout = QHBoxLayout()
        readout.setSpacing(10)
        self.hz_label = label("10.0 Hz", "BigReadout")
        self.band_label = label("Alpha", "Muted")
        readout.addStretch(1)
        readout.addWidget(self.hz_label)
        readout.addWidget(self.band_label, 0, Qt.AlignBottom)
        readout.addStretch(1)
        lay.addLayout(readout)
        self.hz_slider = SliderRow("Beat", 0, 1000, hz_to_slider(10), lambda v: f"{slider_to_hz(v):.1f}", 56)
        self.hz_slider.valueChanged.connect(lambda v: self.set_beat(slider_to_hz(v), from_slider=True, user=True))
        lay.addWidget(self.hz_slider)
        self.desc = label("", "Callout", wrap=True)
        lay.addWidget(self.desc)
        self.carrier = SliderRow("Carrier", 80, 500, 200, lambda v: f"{v}Hz", 56)
        self.carrier.valueChanged.connect(self._carrier)
        lay.addWidget(self.carrier)
        self.bin_vol = SliderRow("Volume", 0, 100, 35, lambda v: f"{v}%", 56)
        self.bin_vol.valueChanged.connect(self._bin_vol)
        lay.addWidget(self.bin_vol)
        root.addWidget(c)

        # ------------------------------------------------ ambience
        c, lay = card()
        self.amb_toggle = QPushButton("Off")
        self.amb_toggle.setObjectName("Toggle")
        self.amb_toggle.setCheckable(True)
        self.amb_toggle.setCursor(Qt.PointingHandCursor)
        self.amb_toggle.toggled.connect(self._amb_toggled)
        lay.addLayout(hrow(label("Ambience", "H3"), None, self.amb_toggle))
        grid = QGridLayout()
        grid.setSpacing(8)
        self.amb_group = QButtonGroup(self)
        self.amb_cards: dict[str, PresetCard] = {}
        for i, (key, title, sub) in enumerate(AMBIENTS):
            pc = PresetCard(title, sub)
            self.amb_group.addButton(pc)
            pc.clicked.connect(lambda _=False, k=key: self.set_ambient(k, user=True))
            self.amb_cards[key] = pc
            grid.addWidget(pc, i // 3, i % 3)
        lay.addLayout(grid)
        self.amb_vol = SliderRow("Volume", 0, 100, 40, lambda v: f"{v}%", 56)
        self.amb_vol.valueChanged.connect(self._amb_vol)
        lay.addWidget(self.amb_vol)
        lay.addWidget(label("Generated live on your computer, so no files or internet are needed.", "Fine", wrap=True))
        root.addWidget(c)

        self._restore()

    # ------------------------------------------------------------ state
    def _restore(self):
        self._applying = True
        self.set_beat(float(self.s.value("bin/hz", 10.0)))
        self.carrier.setValue(int(self.s.value("bin/carrier", 200)))
        self.bin_vol.setValue(int(self.s.value("bin/vol", 35)))
        self.set_ambient(str(self.s.value("amb/kind", "pad")))
        self.amb_vol.setValue(int(self.s.value("amb/vol", 40)))
        self._applying = False
        self.engine.set_carrier(self.carrier.value())
        self.engine.set_binaural_volume(self.bin_vol.value() / 100)
        self.engine.set_ambient_volume(self.amb_vol.value() / 100)

    def set_beat(self, hz: float, from_slider: bool = False, user: bool = False):
        hz = max(HZ_MIN, min(HZ_MAX, hz))
        self.hz_label.setText(f"{hz:.1f} Hz")
        b = band_for(hz)
        self.band_label.setText(b["label"])
        self.desc.setText(f"<b>{b['label']} · {b['sub']}</b><br>{b['desc']}")
        if b["key"] in self.band_cards:
            self.band_cards[b["key"]].setChecked(True)
        if not from_slider:
            self.hz_slider.slider.blockSignals(True)
            self.hz_slider.setValue(hz_to_slider(hz))
            self.hz_slider.readout.setText(f"{hz:.1f}")
            self.hz_slider.slider.blockSignals(False)
        self.engine.set_beat(hz)
        self.viz.speed = hz
        self.s.setValue("bin/hz", hz)
        if user:
            self._clear_mode()

    def set_ambient(self, key: str, user: bool = False):
        if key in self.amb_cards:
            self.amb_cards[key].setChecked(True)
        self.engine.set_ambient_kind(key)
        self.s.setValue("amb/kind", key)
        if user:
            self._clear_mode()
            if not self.amb_toggle.isChecked():
                self.amb_toggle.setChecked(True)

    def _carrier(self, v):
        self.engine.set_carrier(v)
        self.s.setValue("bin/carrier", v)

    def _bin_vol(self, v):
        self.engine.set_binaural_volume(v / 100)
        self.s.setValue("bin/vol", v)

    def _amb_vol(self, v):
        self.engine.set_ambient_volume(v / 100)
        self.s.setValue("amb/vol", v)

    def _bin_toggled(self, on):
        self.bin_toggle.setText("On" if on else "Off")
        self.engine.set_binaural(on)
        self._sync_active()

    def _amb_toggled(self, on):
        self.amb_toggle.setText("On" if on else "Off")
        self.engine.set_ambient(on)
        self._sync_active()

    def _sync_active(self):
        active = self.bin_toggle.isChecked() or self.amb_toggle.isChecked()
        self.viz.active = active
        self.viz.update()
        if not active:
            self._clear_mode()
        self.activeChanged.emit(active)

    def _clear_mode(self):
        for pc in self.mode_cards.values():
            pc.setChecked(False)

    def is_active(self) -> bool:
        return self.bin_toggle.isChecked() or self.amb_toggle.isChecked()

    # ------------------------------------------------------------ modes
    def apply_mode(self, key: str):
        card_ = self.mode_cards[key]
        if not card_.isChecked():  # clicked an active mode -> stop everything
            self.stop_all()
            return
        _k, _t, _s, hz, amb = next(m for m in FOCUS_MODES if m[0] == key)
        self.set_beat(hz)
        self.set_ambient(amb)
        for k, pc in self.mode_cards.items():
            pc.setChecked(k == key)
        self.bin_toggle.setChecked(True)
        self.amb_toggle.setChecked(True)
        self.s.setValue("mode/last", key)

    def start_all(self):
        self.bin_toggle.setChecked(True)
        self.amb_toggle.setChecked(True)

    def stop_all(self):
        self.bin_toggle.setChecked(False)
        self.amb_toggle.setChecked(False)
        self._clear_mode()

    def set_colors(self, track, accent):
        self.viz.setColors(track, accent)


class TimerPanel(QWidget):
    """Pomodoro-style focus timer."""

    phaseChanged = Signal(str, bool)  # phase, running
    phaseCompleted = Signal(str, str)  # finished phase, next phase

    PHASES = {"focus": "Focus", "short": "Short break", "long": "Long break"}

    def __init__(self, settings: QSettings):
        super().__init__()
        self.s = settings
        self.phase = "focus"
        self.running = False
        self.completed = 0
        self.remaining = self._duration("focus")
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        c, lay = card()
        self.phase_seg = Segmented([("focus", "Focus"), ("short", "Short"), ("long", "Long")])
        self.phase_seg.set("focus")
        self.phase_seg.changed.connect(self.set_phase)
        lay.addLayout(hrow(label("Focus timer", "H3"), None))
        lay.addWidget(self.phase_seg)

        ring_wrap = QWidget()
        rl = QGridLayout(ring_wrap)
        rl.setContentsMargins(0, 4, 0, 4)
        self.ring = Ring(176)
        rl.addWidget(self.ring, 0, 0, Qt.AlignCenter)
        inner = QVBoxLayout()
        inner.setSpacing(0)
        self.readout = label("25:00", "TimerReadout")
        self.readout.setAlignment(Qt.AlignCenter)
        self.sub = label("Focus", "Muted")
        self.sub.setAlignment(Qt.AlignCenter)
        inner.addStretch(1)
        inner.addWidget(self.readout)
        inner.addWidget(self.sub)
        inner.addStretch(1)
        rl.addLayout(inner, 0, 0, Qt.AlignCenter)
        lay.addWidget(ring_wrap)

        self.start_btn = QPushButton("Start")
        self.start_btn.setObjectName("Primary")
        self.start_btn.setCursor(Qt.PointingHandCursor)
        self.start_btn.clicked.connect(self.toggle)
        self.reset_btn = QPushButton("Reset")
        self.reset_btn.setCursor(Qt.PointingHandCursor)
        self.reset_btn.clicked.connect(self.reset)
        lay.addLayout(hrow(self.start_btn, self.reset_btn))
        self.dots = label("", "Mono")
        self.dots.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.dots)
        self.with_sound = QCheckBox("Start soundscape with focus sessions")
        self.with_sound.setChecked(self.s.value("timer/with_sound", True, type=bool))
        self.with_sound.toggled.connect(lambda v: self.s.setValue("timer/with_sound", v))
        lay.addWidget(self.with_sound)
        root.addWidget(c)

        self.tick = QTimer(self)
        self.tick.setInterval(1000)
        self.tick.timeout.connect(self._tick)
        self._render()

    def _duration(self, phase: str) -> int:
        defaults = {"focus": 25, "short": 5, "long": 15}
        return int(self.s.value(f"timer/{phase}", defaults[phase])) * 60

    def set_phase(self, phase: str):
        self.phase = phase
        self.phase_seg.set(phase)
        self.running = False
        self.tick.stop()
        self.remaining = self._duration(phase)
        self._render()
        self.phaseChanged.emit(phase, False)

    def toggle(self):
        self.running = not self.running
        if self.running:
            self.tick.start()
        else:
            self.tick.stop()
        self._render()
        self.phaseChanged.emit(self.phase, self.running)

    def reset(self):
        self.set_phase(self.phase)

    def durations_changed(self):
        if not self.running:
            self.remaining = self._duration(self.phase)
            self._render()

    def _tick(self):
        self.remaining -= 1
        if self.remaining <= 0:
            self.tick.stop()
            self.running = False
            finished = self.phase
            if finished == "focus":
                self.completed += 1
                every = int(self.s.value("timer/long_every", 4))
                nxt = "long" if self.completed % every == 0 else "short"
            else:
                nxt = "focus"
            self.phase = nxt
            self.phase_seg.set(nxt)
            self.remaining = self._duration(nxt)
            self._render()
            self.phaseCompleted.emit(finished, nxt)
            return
        self._render()

    def _render(self):
        m, s = divmod(max(0, self.remaining), 60)
        self.readout.setText(f"{m:02d}:{s:02d}")
        total = self._duration(self.phase)
        self.ring.setProgress(1 - self.remaining / total if total else 0)
        self.sub.setText(self.PHASES[self.phase] + ("" if self.running else " · paused" if self.remaining != total else ""))
        self.start_btn.setText("Pause" if self.running else ("Resume" if self.remaining != total else "Start"))
        every = int(self.s.value("timer/long_every", 4))
        done = self.completed % every
        self.dots.setText("  ".join("●" if i < done else "○" for i in range(every)) + f"     {self.completed} done today")

    def set_colors(self, track, accent):
        self.ring.setColors(track, accent)
