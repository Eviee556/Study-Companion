"""Windows-only niceties: system-wide hotkeys and a dark title bar. No-ops elsewhere."""
from __future__ import annotations

import ctypes
import sys

from PySide6.QtCore import QAbstractNativeEventFilter, QObject, Signal

IS_WIN = sys.platform == "win32"

MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MOD_NOREPEAT = 0x1, 0x2, 0x4, 0x8, 0x4000
WM_HOTKEY = 0x0312

_VK = {**{chr(c): c for c in range(0x41, 0x5B)}, **{str(d): 0x30 + d for d in range(10)},
       "SPACE": 0x20, **{f"F{i}": 0x6F + i for i in range(1, 13)}}


def parse_combo(combo: str) -> tuple[int, int] | None:
    mods, vk = 0, None
    for part in [p.strip().upper() for p in combo.split("+") if p.strip()]:
        if part in ("CTRL", "CONTROL"):
            mods |= MOD_CONTROL
        elif part == "ALT":
            mods |= MOD_ALT
        elif part == "SHIFT":
            mods |= MOD_SHIFT
        elif part in ("WIN", "META"):
            mods |= MOD_WIN
        else:
            vk = _VK.get(part)
    if vk is None or not mods:
        return None
    return mods | MOD_NOREPEAT, vk


class _Filter(QAbstractNativeEventFilter):
    def __init__(self, owner: "GlobalHotkeys"):
        super().__init__()
        self.owner = owner

    def nativeEventFilter(self, event_type, message):
        return self.owner._filter(event_type, message)


class GlobalHotkeys(QObject):
    """RegisterHotKey-based global shortcuts. Emits triggered(name).

    Install with: app.installNativeEventFilter(hotkeys.filter)
    """

    triggered = Signal(str)

    def __init__(self):
        super().__init__()
        self.filter = _Filter(self)
        self._ids: dict[int, str] = {}
        self._next = 0xB000
        self.failed: list[str] = []

    def register(self, bindings: dict[str, str]):
        """bindings: name -> 'Ctrl+Alt+S'. Re-registers everything."""
        self.unregister_all()
        self.failed = []
        if not IS_WIN:
            return
        user32 = ctypes.windll.user32
        for name, combo in bindings.items():
            parsed = parse_combo(combo)
            if not parsed:
                self.failed.append(combo)
                continue
            hid = self._next
            self._next += 1
            if user32.RegisterHotKey(None, hid, parsed[0], parsed[1]):
                self._ids[hid] = name
            else:
                self.failed.append(combo)

    def unregister_all(self):
        if IS_WIN:
            for hid in self._ids:
                ctypes.windll.user32.UnregisterHotKey(None, hid)
        self._ids.clear()

    def _filter(self, event_type, message):
        if IS_WIN and event_type in (b"windows_generic_MSG", "windows_generic_MSG"):
            from ctypes import wintypes
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY and msg.wParam in self._ids:
                self.triggered.emit(self._ids[msg.wParam])
                return True, 0
        return False, 0


def dark_title_bar(widget, dark: bool = True):
    if not IS_WIN:
        return
    try:
        hwnd = int(widget.winId())
        val = ctypes.c_int(1 if dark else 0)
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (new / old builds)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), ctypes.sizeof(val)) == 0:
                break
    except Exception:
        pass
