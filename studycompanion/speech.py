"""Read-aloud engines with word-level progress.

SystemVoice  - the OS voices through QTextToSpeech (WinRT/SAPI on Windows). Uses the engine's
               word-boundary signal when available, otherwise a calibrated timer estimate.
StudioVoice  - your own TTS server (e.g. a Chatterbox/OpenAI-compatible `/v1/audio/speech`
               endpoint). Audio is fetched per sentence chunk, the next chunk is prefetched,
               and words are highlighted proportionally across each chunk.

Both speak short sentence chunks, so jumping to a word or changing speed restarts instantly.
"""
from __future__ import annotations

import json
import sys

from PySide6.QtCore import QBuffer, QByteArray, QElapsedTimer, QObject, QTimer, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtTextToSpeech import QTextToSpeech, QVoice

from .text import Token, chunks, token_at


class ReaderEngine(QObject):
    word = Signal(int)          # index of the word being spoken
    state = Signal(str)         # "playing" | "paused" | "stopped" | "loading"
    finished = Signal()
    error = Signal(str)

    def __init__(self):
        super().__init__()
        self.text = ""
        self.tokens: list[Token] = []
        self.speed = 1.0
        self.current = 0
        self._playing = False

    def load(self, text: str, tokens: list[Token]):
        self.stop()
        self.text, self.tokens = text, tokens
        self.current = 0

    def is_playing(self) -> bool:
        return self._playing

    def play_from(self, index: int): ...
    def stop(self): ...

    def pause(self):
        idx = self.current
        self.stop()
        self.current = idx
        self.state.emit("paused")

    def set_speed(self, s: float):
        self.speed = s
        if self._playing:
            self.play_from(self.current)


# ======================================================================= system voice
class SystemVoice(ReaderEngine):
    def __init__(self):
        super().__init__()
        engines = QTextToSpeech.availableEngines()
        pref = []
        if sys.platform == "win32":
            pref = ["winrt", "sapi"]
        elif sys.platform == "darwin":
            pref = ["darwin", "macos"]
        else:
            pref = ["speechd", "flite"]
        name = next((e for e in pref if e in engines), engines[0] if engines else "")
        self.engine_name = name
        self.tts = QTextToSpeech(name, self) if name else QTextToSpeech(self)
        self.word_progress = bool(self.tts.engineCapabilities() & QTextToSpeech.Capability.WordByWordProgress)
        self.tts.sayingWord.connect(self._on_word)
        self.tts.stateChanged.connect(self._on_state)
        self.tts.errorOccurred.connect(lambda _r, msg: self.error.emit(msg))
        self._queue: list[tuple[int, int]] = []
        self._chunk: tuple[int, int] | None = None
        self._gen = 0
        self._est = QTimer(self)
        self._est.setInterval(40)
        self._est.timeout.connect(self._estimate_tick)
        self._clock = QElapsedTimer()
        self._got_word = False
        self._spoke = False

    # voices
    def voices(self) -> list[QVoice]:
        return list(self.tts.availableVoices())

    def set_voice_name(self, name: str):
        for v in self.tts.availableVoices():
            if v.name() == name:
                was = self._playing
                self.stop()
                self.tts.setVoice(v)
                if was:
                    self.play_from(self.current)
                return

    def voice_name(self) -> str:
        return self.tts.voice().name()

    def _rate(self) -> float:
        s = self.speed
        return max(-1.0, min(1.0, (s - 1.0) if s >= 1 else (s - 1.0) * 2))

    # control
    def play_from(self, index: int):
        if not self.tokens:
            return
        self._gen += 1
        self._queue = chunks(self.tokens, max(0, min(index, len(self.tokens) - 1)))
        self._playing = True
        self._chunk = None
        self.tts.stop()
        self.tts.setRate(self._rate())
        self.state.emit("playing")
        QTimer.singleShot(0, lambda g=self._gen: self._next(g))

    def stop(self):
        self._gen += 1
        self._playing = False
        self._queue = []
        self._chunk = None
        self._est.stop()
        self.tts.stop()
        self.state.emit("stopped")

    def _next(self, gen):
        if gen != self._gen or not self._playing:
            return
        if not self._queue:
            self._playing = False
            self._est.stop()
            self.state.emit("stopped")
            self.finished.emit()
            return
        self._chunk = self._queue.pop(0)
        a, b = self._chunk
        self.current = a
        self.word.emit(a)
        start, end = self.tokens[a].start, self.tokens[b].end
        self._got_word = False
        self._spoke = False
        self._clock.start()
        if not self.word_progress:
            self._est.start()
        self.tts.say(self.text[start:end])

    def _on_word(self, _word: str, _id: int, start: int, _length: int):
        if not self._chunk or not self._playing:
            return
        self._got_word = True
        a, _b = self._chunk
        base = self.tokens[a].start
        idx = token_at(self.tokens, base + start)
        if idx != self.current:
            self.current = idx
            self.word.emit(idx)

    def _estimate_tick(self):
        """Fallback when the engine has no word-boundary events: ~2.9 words/s at 1x."""
        if not self._chunk or self._got_word:
            return
        a, b = self._chunk
        wps = 2.9 * self.speed
        idx = min(b, a + int(self._clock.elapsed() / 1000 * wps))
        if idx != self.current:
            self.current = idx
            self.word.emit(idx)

    def _on_state(self, st):
        if st == QTextToSpeech.State.Speaking:
            self._spoke = True
        elif st == QTextToSpeech.State.Ready and self._playing and self._chunk is not None and self._spoke:
            gen = self._gen
            self._chunk = None
            QTimer.singleShot(0, lambda: self._next(gen))
        elif st == QTextToSpeech.State.Error:
            self.error.emit(self.tts.errorString() or "Speech engine error")


# ======================================================================= studio API
class StudioVoice(ReaderEngine):
    def __init__(self):
        super().__init__()
        self.base_url = "http://localhost:8000"
        self.path = "/v1/audio/speech"
        self.api_key = ""
        self.voice = "default"
        self.model = "chatterbox"
        self.net = QNetworkAccessManager(self)
        self.out = QAudioOutput(self)
        self.player = QMediaPlayer(self)
        self.player.setAudioOutput(self.out)
        self.player.positionChanged.connect(self._on_pos)
        self.player.mediaStatusChanged.connect(self._on_status)
        self.player.errorOccurred.connect(lambda _e, s: self.error.emit(s))
        self._queue: list[tuple[int, int]] = []
        self._cache: dict[tuple[int, int], QByteArray] = {}
        self._pending: dict[tuple[int, int], QNetworkReply] = {}
        self._chunk: tuple[int, int] | None = None
        self._buf: QBuffer | None = None
        self._gen = 0

    def configure(self, base_url: str, api_key: str, path: str, voice: str):
        self.base_url = base_url.rstrip("/") or "http://localhost:8000"
        self.api_key = api_key
        self.path = path if path.startswith("/") else "/" + path
        self.voice = voice or "default"
        self._cache.clear()

    def load(self, text, tokens):
        super().load(text, tokens)
        self._cache.clear()

    def play_from(self, index: int):
        if not self.tokens:
            return
        self._halt()
        self._gen += 1
        self._queue = chunks(self.tokens, max(0, min(index, len(self.tokens) - 1)))
        self._playing = True
        self._advance()

    def stop(self):
        self._halt()
        self._playing = False
        self.state.emit("stopped")

    def _halt(self):
        self._gen += 1
        self._queue = []
        self._chunk = None
        for r in self._pending.values():
            r.abort()
        self._pending.clear()
        self.player.stop()

    def set_speed(self, s):
        self.speed = s
        self.player.setPlaybackRate(s)

    def _request(self, ch: tuple[int, int]):
        if ch in self._cache or ch in self._pending:
            return
        a, b = ch
        req = QNetworkRequest(QUrl(self.base_url + self.path))
        req.setHeader(QNetworkRequest.ContentTypeHeader, "application/json")
        req.setTransferTimeout(60000)
        if self.api_key:
            req.setRawHeader(b"Authorization", f"Bearer {self.api_key}".encode())
            req.setRawHeader(b"X-API-Key", self.api_key.encode())
        body = json.dumps({
            "model": self.model, "input": self.text[self.tokens[a].start:self.tokens[b].end],
            "voice": self.voice, "response_format": "wav",
        }).encode()
        reply = self.net.post(req, QByteArray(body))
        self._pending[ch] = reply
        gen = self._gen
        reply.finished.connect(lambda: self._on_reply(ch, reply, gen))

    def _on_reply(self, ch, reply: QNetworkReply, gen):
        self._pending.pop(ch, None)
        reply.deleteLater()
        if gen != self._gen:
            return
        if reply.error() != QNetworkReply.NoError:
            if reply.error() != QNetworkReply.OperationCanceledError:
                self.error.emit(f"Voice API: {reply.errorString()}")
                self.stop()
            return
        self._cache[ch] = reply.readAll()
        if self._chunk == ch and self.player.playbackState() != QMediaPlayer.PlayingState:
            self._play_chunk(ch)

    def _advance(self):
        if not self._playing:
            return
        if not self._queue:
            self._playing = False
            self.state.emit("stopped")
            self.finished.emit()
            return
        self._chunk = self._queue.pop(0)
        self.current = self._chunk[0]
        self.word.emit(self.current)
        if self._chunk in self._cache:
            self._play_chunk(self._chunk)
        else:
            self.state.emit("loading")
            self._request(self._chunk)
        if self._queue:
            self._request(self._queue[0])  # prefetch

    def _play_chunk(self, ch):
        data = self._cache.get(ch)
        if data is None:
            return
        self._buf = QBuffer(self)
        self._buf.setData(data)
        self._buf.open(QBuffer.ReadOnly)
        self.player.setSourceDevice(self._buf, QUrl("chunk.wav"))
        self.player.setPlaybackRate(self.speed)
        self.player.play()
        self.state.emit("playing")

    def _on_pos(self, pos):
        if not self._chunk:
            return
        dur = self.player.duration()
        if dur <= 0:
            return
        a, b = self._chunk
        start, end = self.tokens[a].start, self.tokens[b].end
        char = start + (end - start) * min(1.0, pos / dur)
        idx = max(a, min(b, token_at(self.tokens, int(char))))
        if idx != self.current:
            self.current = idx
            self.word.emit(idx)

    def _on_status(self, st):
        if st == QMediaPlayer.EndOfMedia and self._playing:
            self._cache.pop(self._chunk, None)
            self._advance()
