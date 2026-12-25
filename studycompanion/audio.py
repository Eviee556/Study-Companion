"""Real-time soundscape synthesis: binaural beats + ambient beds, mixed and streamed via QAudioSink.

Everything is generated locally with numpy. Parameter changes are ramped per block so sliders
never click.
"""
from __future__ import annotations

import threading

import numpy as np
from PySide6.QtCore import QIODevice, QObject, QTimer
from PySide6.QtMultimedia import QAudio, QAudioFormat, QAudioSink, QMediaDevices

SR = 44100
TAU = 2 * np.pi

BANDS = [
    # key, label, subtitle, range, default hz, description
    ("delta", "Delta", "deep rest", (1.0, 4.0), 2.5,
     "Very slow waves associated with deep sleep. Best for winding down after a study block, not for reading."),
    ("theta", "Theta", "meditative", (4.0, 8.0), 6.0,
     "Drowsy, dreamy states. Good for relaxed review and memory work when you don't need sharp attention."),
    ("alpha", "Alpha", "relaxed focus", (8.0, 13.0), 10.0,
     "Relaxed alertness. A gentle background for reading and steady-paced studying without feeling keyed up."),
    ("beta", "Beta", "active study", (13.0, 30.0), 16.0,
     "Alert, engaged thinking. Pair with problem solving, note-taking or dense material."),
    ("gamma", "Gamma", "peak attention", (30.0, 45.0), 40.0,
     "Fast waves linked to high-level processing. Use in short bursts; some people find it tiring."),
]

AMBIENTS = [
    ("pad", "Soft pad", "warm drone"),
    ("rain", "Rain", "steady shower"),
    ("ocean", "Ocean", "slow swells"),
    ("brown", "Brown noise", "deep rumble"),
    ("pink", "Pink noise", "balanced hush"),
    ("stream", "Stream", "flowing water"),
]


def band_for(hz: float) -> dict:
    for b in BANDS:
        lo, hi = b[3]
        if hz < hi or b is BANDS[-1]:
            return {"key": b[0], "label": b[1], "sub": b[2], "desc": b[5]}
    return {}


# ------------------------------------------------------------------ ambient textures
def _shaped_noise(n: int, slope: float, rng: np.random.Generator, lo: float = 20, hi: float = 16000) -> np.ndarray:
    """Noise with a 1/f^slope spectrum, built in the frequency domain (loops seamlessly)."""
    spec = rng.normal(size=n // 2 + 1) + 1j * rng.normal(size=n // 2 + 1)
    f = np.fft.rfftfreq(n, 1 / SR)
    f[0] = 1
    gain = 1 / np.power(f, slope / 2)
    gain[(f < lo) | (f > hi)] = 0
    x = np.fft.irfft(spec * gain, n)
    return (x / (np.max(np.abs(x)) + 1e-9)).astype(np.float32)


def _bandpass(x: np.ndarray, lo: float, hi: float) -> np.ndarray:
    n = len(x)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    X[(f < lo) | (f > hi)] = 0
    y = np.fft.irfft(X, n)
    return (y / (np.max(np.abs(y)) + 1e-9)).astype(np.float32)


def _norm(x):
    return (x / (np.max(np.abs(x)) + 1e-9)).astype(np.float32)


def build_texture(kind: str, seconds: int = 24, seed: int = 7) -> np.ndarray:
    """Return a stereo (n, 2) float32 loop for a noise-based ambience."""
    rng = np.random.default_rng(seed + sum(map(ord, kind)))
    n = SR * seconds
    t = np.arange(n) / SR
    chans = []
    for c in range(2):
        if kind == "brown":
            x = _shaped_noise(n, 2.0, rng, 20, 2500)
        elif kind == "pink":
            x = _shaped_noise(n, 1.0, rng, 30, 14000) * 0.8
        elif kind == "rain":
            bed = _shaped_noise(n, 0.6, rng, 400, 12000) * 0.55
            drops = np.zeros(n, np.float32)
            count = seconds * 140
            pos = rng.integers(0, n - 400, count)
            env = np.exp(-np.arange(300) / 40.0).astype(np.float32)
            for p_, a in zip(pos, rng.uniform(0.05, 0.4, count)):
                drops[p_:p_ + 300] += env * a * rng.choice([-1, 1])
            drops = _bandpass(drops, 1500, 9000) * 0.5
            x = bed + drops
        elif kind == "ocean":
            base = _shaped_noise(n, 1.6, rng, 40, 6000)
            # swells: periodic over the loop so it repeats seamlessly
            periods = [seconds / 3, seconds / 2]
            sw = 0.55 + 0.45 * (0.6 * np.sin(TAU * t / periods[0] + c * 0.7) + 0.4 * np.sin(TAU * t / periods[1] + 1.3))
            sw = np.clip(sw, 0.05, 1.0) ** 2
            hiss = _shaped_noise(n, 0.5, rng, 2000, 10000) * 0.25 * sw
            x = base * (0.25 + 0.75 * sw) + hiss
        elif kind == "stream":
            x = _bandpass(_shaped_noise(n, 0.9, rng, 100, 12000), 300, 5000)
            gurgle = 0.6 + 0.4 * np.sin(TAU * t * (1.0 / seconds) * np.round(rng.uniform(20, 40)) + rng.uniform(0, 6))
            x = x * gurgle
        else:
            x = np.zeros(n, np.float32)
        chans.append(_norm(x) * 0.8)
    return np.stack(chans, axis=1).astype(np.float32)


# ------------------------------------------------------------------ generator device
class _Ramp:
    __slots__ = ("cur", "target", "rate")

    def __init__(self, v, rate=0.0005):
        self.cur = v
        self.target = v
        self.rate = rate  # per-sample smoothing coefficient

    def block(self, n):
        rate = self.rate
        """Exponential-ish smoothing towards target over a block."""
        start = self.cur
        diff = self.target - start
        if abs(diff) < 1e-6:
            return np.full(n, start, np.float32)
        k = 1 - (1 - rate) ** n
        end = start + diff * k
        if abs(self.target - end) < 1e-4:
            end = self.target
        self.cur = end
        return np.linspace(start, end, n, dtype=np.float32)


class Generator(QIODevice):
    def __init__(self):
        super().__init__()
        self.lock = threading.Lock()
        # binaural
        self.bin_on = _Ramp(0.0, 0.00006)   # ~0.4 s fades
        self.bin_vol = 0.35
        self.beat = _Ramp(10.0, 0.0002)
        self.carrier = _Ramp(200.0, 0.0002)
        self.phL = 0.0
        self.phR = 0.0
        # ambient
        self.amb_on = _Ramp(0.0, 0.00006)
        self.amb_vol = 0.4
        self.amb_kind = "pad"
        self.textures: dict[str, np.ndarray] = {}
        self.tex_pos = 0
        self.pad_ph = np.zeros(8)
        self.pad_t = 0.0
        # master
        self.duck = _Ramp(1.0, 0.00008)
        self.chime: np.ndarray | None = None
        self.chime_pos = 0
        self.master = _Ramp(1.0)

    # QIODevice API
    def isSequential(self):
        return True

    def bytesAvailable(self):
        return 4096 * 8 + super().bytesAvailable()

    def writeData(self, data):
        return 0

    def readData(self, maxlen):
        # Never return more than maxlen bytes: the audio backend copies into a buffer of exactly that size.
        frames = min(4096, int(maxlen) // 8)
        if frames <= 0:
            return b""
        try:
            with self.lock:
                buf = self._render(frames)
            return buf.tobytes()
        except Exception:
            import traceback
            traceback.print_exc()
            return bytes(frames * 8)  # silence rather than an exception inside the audio thread

    # synthesis
    def _render(self, n: int) -> np.ndarray:
        out = np.zeros((n, 2), np.float32)
        on_b = self.bin_on.block(n)
        if on_b[-1] > 1e-4 or on_b[0] > 1e-4:
            beat = self.beat.block(n)
            car = self.carrier.block(n)
            fL = car - beat / 2
            fR = car + beat / 2
            phL = self.phL + np.cumsum(TAU * fL / SR)
            phR = self.phR + np.cumsum(TAU * fR / SR)
            self.phL = float(phL[-1] % TAU)
            self.phR = float(phR[-1] % TAU)
            g = on_b * self.bin_vol * 0.5
            out[:, 0] += np.sin(phL) * g
            out[:, 1] += np.sin(phR) * g
        on_a = self.amb_on.block(n)
        if on_a[-1] > 1e-4 or on_a[0] > 1e-4:
            g = on_a * self.amb_vol
            if self.amb_kind == "pad":
                out += self._pad(n) * g[:, None] * 0.55
            else:
                tex = self.textures.get(self.amb_kind)
                if tex is not None:
                    idx = (self.tex_pos + np.arange(n)) % len(tex)
                    self.tex_pos = int((self.tex_pos + n) % len(tex))
                    out += tex[idx] * g[:, None] * 0.6
        out *= (self.duck.block(n) * self.master.block(n))[:, None]
        if self.chime is not None:
            seg = self.chime[self.chime_pos:self.chime_pos + n]
            out[: len(seg)] += seg[:, None]
            self.chime_pos += n
            if self.chime_pos >= len(self.chime):
                self.chime = None
        np.clip(out, -1, 1, out=out)
        return out

    def _pad(self, n: int) -> np.ndarray:
        # A soft, slowly breathing chord (A2, E3, A3, C#4, E4, B4) with gentle detune.
        freqs = np.array([110.0, 164.81, 220.0, 277.18, 329.63, 493.88, 110.4, 220.6])
        amps = np.array([0.30, 0.22, 0.20, 0.12, 0.12, 0.06, 0.18, 0.12])
        t = self.pad_t + np.arange(n) / SR
        self.pad_t += n / SR
        steps = TAU * freqs / SR
        ph = self.pad_ph[:, None] + np.outer(steps, np.arange(1, n + 1))
        self.pad_ph = ph[:, -1] % TAU
        lfo = 0.65 + 0.35 * np.sin(TAU * t[None, :] * np.array([0.05, 0.07, 0.04, 0.09, 0.06, 0.03, 0.055, 0.045])[:, None]
                                    + np.arange(8)[:, None])
        voices = np.sin(ph) * (amps[:, None] * lfo)
        left = voices[[0, 1, 3, 5, 6]].sum(axis=0)
        right = voices[[0, 2, 4, 5, 7]].sum(axis=0)
        return np.stack([left, right], axis=1).astype(np.float32)


class SoundscapeEngine(QObject):
    """Owns the audio sink and exposes simple setters for the UI."""

    def __init__(self):
        super().__init__()
        self.gen = Generator()
        self.gen.open(QIODevice.ReadOnly)
        self.sink: QAudioSink | None = None
        self.available = True
        self._texture_thread: threading.Thread | None = None
        self._idle = QTimer(self)
        self._idle.setInterval(4000)
        self._idle.timeout.connect(self._maybe_suspend)
        self._devices = QMediaDevices(self)
        self._devices.audioOutputsChanged.connect(self._restart_sink)

    # --- lifecycle
    def _ensure_sink(self):
        if self.sink is not None:
            if self.sink.state() in (QAudio.SuspendedState, QAudio.IdleState):
                self.sink.resume()
            return
        dev = QMediaDevices.defaultAudioOutput()
        if dev.isNull():
            self.available = False
            return
        fmt = QAudioFormat()
        fmt.setSampleRate(SR)
        fmt.setChannelCount(2)
        fmt.setSampleFormat(QAudioFormat.Float)
        self.sink = QAudioSink(dev, fmt, self)
        self.sink.setBufferSize(SR * 8 // 5)  # ~200 ms
        self.sink.stateChanged.connect(self._sink_state)
        self.sink.start(self.gen)
        self._idle.start()

    def _sink_state(self, state):
        # Device unplugged / default device changed: rebuild the sink on the new default device.
        if self.sink is not None and state == QAudio.StoppedState and self.sink.error() != QAudio.NoError:
            self._restart_sink()

    def _restart_sink(self):
        old, self.sink = self.sink, None
        if old is not None:
            try:
                old.stateChanged.disconnect(self._sink_state)
            except (RuntimeError, TypeError):
                pass
            old.stop()
            old.deleteLater()
        g = self.gen
        if g.bin_on.target > 0 or g.amb_on.target > 0 or g.chime is not None:
            QTimer.singleShot(300, self._ensure_sink)

    def _maybe_suspend(self):
        g = self.gen
        if self.sink and g.chime is None and g.bin_on.target == 0 and g.amb_on.target == 0 and g.bin_on.cur < 1e-4 and g.amb_on.cur < 1e-4:
            self.sink.suspend()

    def prepare_textures(self):
        """Build the noise loops in the background (takes ~1 s)."""
        if self._texture_thread:
            return

        def work():
            for key, _l, _s in AMBIENTS:
                if key != "pad":
                    tex = build_texture(key)
                    with self.gen.lock:
                        self.gen.textures[key] = tex
        self._texture_thread = threading.Thread(target=work, daemon=True)
        self._texture_thread.start()

    # --- binaural
    def set_binaural(self, on: bool):
        if on:
            self._ensure_sink()
        with self.gen.lock:
            self.gen.bin_on.target = 1.0 if on else 0.0

    def set_beat(self, hz: float):
        with self.gen.lock:
            self.gen.beat.target = float(hz)

    def set_carrier(self, hz: float):
        with self.gen.lock:
            self.gen.carrier.target = float(hz)

    def set_binaural_volume(self, v: float):
        with self.gen.lock:
            self.gen.bin_vol = float(v)

    # --- ambient
    def set_ambient(self, on: bool):
        if on:
            self.prepare_textures()
            self._ensure_sink()
        with self.gen.lock:
            self.gen.amb_on.target = 1.0 if on else 0.0

    def set_ambient_kind(self, kind: str):
        with self.gen.lock:
            self.gen.amb_kind = kind
            self.gen.tex_pos = 0

    def set_ambient_volume(self, v: float):
        with self.gen.lock:
            self.gen.amb_vol = float(v)

    # --- master
    def set_duck(self, ducked: bool, amount: float = 0.45):
        with self.gen.lock:
            self.gen.duck.target = amount if ducked else 1.0

    def set_master(self, v: float):
        with self.gen.lock:
            self.gen.master.target = float(v)

    def play_chime(self):
        """Soft two-note bell used by the focus timer."""
        self._ensure_sink()
        t = np.arange(int(SR * 2.4)) / SR
        bell = np.zeros_like(t)
        for f0, delay in ((659.25, 0.0), (987.77, 0.28)):
            tt = np.clip(t - delay, 0, None)
            env = np.where(t >= delay, np.exp(-tt * 2.6), 0)
            bell += env * (np.sin(TAU * f0 * tt) + 0.35 * np.sin(TAU * f0 * 2.01 * tt))
        with self.gen.lock:
            self.gen.chime = (bell / np.max(np.abs(bell)) * 0.28).astype(np.float32)
            self.gen.chime_pos = 0

    def shutdown(self):
        if self.sink:
            self.sink.stop()
