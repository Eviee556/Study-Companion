"""Persistent library of captured / pasted readings, stored as JSON in the user data folder."""
from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import asdict, dataclass, field

from PySide6.QtCore import QStandardPaths, Qt
from PySide6.QtGui import QImage


def data_dir() -> str:
    d = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
    os.makedirs(os.path.join(d, "thumbs"), exist_ok=True)
    return d


@dataclass
class Entry:
    id: str
    text: str
    created: float
    source: str = "capture"          # capture | clipboard | paste | file
    title: str = ""
    position: int = 0               # last word read
    thumb: str = ""
    pinned: bool = False
    extra: dict = field(default_factory=dict)

    @property
    def display_title(self) -> str:
        if self.title:
            return self.title
        first = self.text.strip().split("\n", 1)[0]
        return (first[:70] + "…") if len(first) > 70 else (first or "Untitled")

    @property
    def words(self) -> int:
        return len(self.text.split())


class Library:
    MAX = 300

    def __init__(self):
        self.dir = data_dir()
        self.path = os.path.join(self.dir, "library.json")
        self.entries: list[Entry] = []
        self.load()

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                raw = json.load(f)
            self.entries = [Entry(**{k: v for k, v in e.items() if k in Entry.__dataclass_fields__}) for e in raw]
        except FileNotFoundError:
            self.entries = []
        except Exception:
            self.entries = []

    def save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump([asdict(e) for e in self.entries], f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)

    def add(self, text: str, source: str, image: QImage | None = None) -> Entry:
        e = Entry(id=uuid.uuid4().hex[:12], text=text, created=time.time(), source=source)
        if image is not None and not image.isNull():
            thumb = image.scaled(360, 220, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            path = os.path.join(self.dir, "thumbs", f"{e.id}.png")
            if thumb.save(path, "PNG"):
                e.thumb = path
        self.entries.insert(0, e)
        self._trim()
        self.save()
        return e

    def get(self, eid: str) -> Entry | None:
        return next((e for e in self.entries if e.id == eid), None)

    def update(self, eid: str, **kw):
        e = self.get(eid)
        if not e:
            return
        for k, v in kw.items():
            setattr(e, k, v)
        self.save()

    def remove(self, eid: str):
        e = self.get(eid)
        if not e:
            return
        if e.thumb and os.path.exists(e.thumb):
            try:
                os.remove(e.thumb)
            except OSError:
                pass
        self.entries.remove(e)
        self.save()

    def _trim(self):
        unpinned = [e for e in self.entries if not e.pinned]
        while len(self.entries) > self.MAX and unpinned:
            victim = unpinned.pop()
            self.entries.remove(victim)
            if victim.thumb and os.path.exists(victim.thumb):
                try:
                    os.remove(victim.thumb)
                except OSError:
                    pass
