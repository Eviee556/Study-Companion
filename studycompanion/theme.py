"""Colour themes and the Qt style sheet built from them.

Palette roles: bg is the desk (window chrome), surface is the sheet the text sits on, mark is the
spoken-word highlighter, the only bright colour.
"""
from __future__ import annotations

from PySide6.QtGui import QColor

PRESETS: dict[str, dict[str, str]] = {
    "Paper": {
        "bg": "#e9e4d7", "surface": "#faf7f0", "surface2": "#f0ece0", "border": "#cdc6b4",
        "text": "#1d1b18", "muted": "#6a6459", "accent": "#7a2a26", "mark": "#f1cf4a", "on_mark": "#1d1b18",
    },
    "Ink": {
        "bg": "#e6e6e0", "surface": "#f9f9f5", "surface2": "#eeeeea", "border": "#c8c9c2",
        "text": "#16181d", "muted": "#626670", "accent": "#26408b", "mark": "#f1cf4a", "on_mark": "#16181d",
    },
    "Night": {
        "bg": "#181614", "surface": "#201d1a", "surface2": "#2a2622", "border": "#3a3530",
        "text": "#ebe5d9", "muted": "#9a9286", "accent": "#d98b6e", "mark": "#d7b23c", "on_mark": "#14120f",
    },
}

DEFAULT_THEME = "Paper"
FONT_UI = '"Segoe UI", "Inter", "Noto Sans", "DejaVu Sans", sans-serif'
FONT_SERIF = '"Georgia", "Cambria", "Noto Serif", "DejaVu Serif", serif'
CURRENT: dict[str, str] = {}   # palette in use, read by widgets that paint themselves


def canonical(name) -> str:
    """Saved names from older versions (Graphite, Slate...) fall back to the default."""
    return name if name in PRESETS else DEFAULT_THEME


def _mix(a: str, b: str, t: float) -> str:
    ca, cb = QColor(a), QColor(b)
    r = round(ca.red() + (cb.red() - ca.red()) * t)
    g = round(ca.green() + (cb.green() - ca.green()) * t)
    bl = round(ca.blue() + (cb.blue() - ca.blue()) * t)
    return QColor(r, g, bl).name()


def _rgba(c: str, alpha: float) -> str:
    q = QColor(c)
    return f"rgba({q.red()},{q.green()},{q.blue()},{alpha:.3f})"


def is_light(c: str) -> bool:
    return QColor(c).lightnessF() > 0.6


def resolve(name: str, overrides: dict[str, str] | None = None) -> dict[str, str]:
    p = dict(PRESETS[canonical(name)])
    custom = {k: v for k, v in (overrides or {}).items() if v and QColor(v).isValid()}
    p.update(custom)
    if "bg" in custom or "surface" in custom:
        p["surface2"] = _mix(p["surface"], p["bg"], 0.5)
    if "text" in custom:
        p["muted"] = _mix(p["text"], p["surface"], 0.45)
    p["on_accent"] = "#15110c" if QColor(p["accent"]).lightnessF() > 0.55 else "#ffffff"
    p["accent_soft"] = _rgba(p["accent"], 0.16)
    p["accent_line"] = _rgba(p["accent"], 0.55)
    p["hover"] = _mix(p["surface2"], p["text"], 0.06)
    p["track"] = _mix(p["surface2"], p["text"], 0.10)
    p["spoken"] = _mix(p["muted"], p["surface"], 0.25)
    return p


def _check_svgs(p: dict[str, str]) -> tuple[str, str]:
    """Square checkbox images for the QCheckBox indicator; returns (off, on) paths usable in QSS."""
    import os
    import tempfile
    d = os.path.join(tempfile.gettempdir(), "study-companion-ui")
    os.makedirs(d, exist_ok=True)
    box = '<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 14 14">'
    imgs = (("off", f'{box}<rect x="0.5" y="0.5" width="13" height="13" fill="none" stroke="{p["muted"]}"/></svg>'),
            ("on", f'{box}<rect x="0.5" y="0.5" width="13" height="13" fill="{p["text"]}" stroke="{p["text"]}"/>'
                   f'<path d="M3.5 7.2 6 9.6 10.5 4.6" fill="none" stroke="{p["surface"]}" stroke-width="1.6"/></svg>'))
    out = []
    for state, svg in imgs:
        path = os.path.join(d, f"check_{state}_{p['text'].strip('#')}_{p['surface'].strip('#')}_{p['muted'].strip('#')}.svg")
        with open(path, "w", encoding="utf-8") as f:
            f.write(svg)
        out.append(path.replace("\\", "/"))
    return out[0], out[1]


def stylesheet(p: dict[str, str]) -> str:
    CURRENT.clear()
    CURRENT.update(p)
    c_off, c_on = _check_svgs(p)
    return f"""
* {{ font-family: {FONT_UI}; color: {p['text']}; outline: none; }}
QMainWindow, #Root {{ background: {p['bg']}; }}
QToolTip {{ background: {p['text']}; color: {p['surface']}; border: none; padding: 4px 8px; }}
#Rule {{ background: {p['border']}; max-height: 1px; min-height: 1px; border: none; }}

/* ---------- top bar ---------- */
#TopBar {{ background: {p['bg']}; }}
#Wordmark {{ font-family: {FONT_SERIF}; font-size: 19px; }}
QPushButton#Tab {{ background: transparent; border: none; border-bottom: 2px solid transparent; border-radius: 0;
                   padding: 0 2px; font-size: 14px; color: {p['muted']}; }}
QPushButton#Tab:hover {{ color: {p['text']}; }}
QPushButton#Tab:checked {{ color: {p['text']}; border-bottom: 2px solid {p['text']}; }}
QPushButton#TextAction {{ padding: 6px 4px; font-size: 13px; }}
QPushButton#TextAction:checked {{ color: {p['accent']}; text-decoration: underline; }}

/* ---------- typography ---------- */
#H1 {{ font-family: {FONT_SERIF}; font-size: 32px; }}
#H2 {{ font-family: {FONT_SERIF}; font-size: 20px; }}
#H3 {{ font-family: {FONT_SERIF}; font-size: 16px; }}
#Eyebrow {{ font-size: 12px; color: {p['muted']}; }}
#Muted {{ color: {p['muted']}; font-size: 12px; }}
#Num {{ font-size: 12px; color: {p['muted']}; }}
#BigReadout {{ font-size: 28px; }}
#TimerReadout {{ font-size: 36px; }}
#Fine {{ color: {p['muted']}; font-size: 12px; }}
#Status {{ font-size: 12px; color: {p['muted']}; }}
#Status[state="busy"] {{ color: {p['accent']}; }}
#EmptyState {{ color: {p['muted']}; font-size: 14px; font-family: {FONT_SERIF}; }}

/* ---------- surfaces ---------- */
#Sheet {{ background: {p['surface']}; border: 1px solid {p['border']}; border-bottom: none; border-radius: 0; }}
#Player {{ background: {p['bg']}; }}
#Drawer {{ background: {p['bg']}; border: none; border-left: 1px solid {p['border']}; }}
#EntryRow {{ background: transparent; border: none; border-bottom: 1px solid {p['border']}; }}
#EntryRow:hover {{ background: {p['surface2']}; }}

/* ---------- buttons ---------- */
QPushButton {{ background: transparent; border: none; border-radius: 0; padding: 6px 0; font-size: 13px; }}
QPushButton:hover {{ text-decoration: underline; }}
QPushButton:disabled {{ color: {p['muted']}; }}
QPushButton#Primary {{ background: {p['accent']}; color: {p['on_accent']}; padding: 8px 20px; }}
QPushButton#Primary:hover {{ background: {_mix(p['accent'], p['text'], 0.18)}; text-decoration: none; }}
QPushButton#Danger:hover {{ color: #b3261e; }}
QPushButton#Small {{ font-size: 12px; padding: 4px 3px; color: {p['muted']}; }}
QPushButton#Small:hover {{ color: {p['text']}; }}
QPushButton#Small:checked {{ color: {p['accent']}; text-decoration: underline; }}
QPushButton#Square {{ border: 1px solid {p['border']}; padding: 0; }}
QPushButton#Square:hover {{ background: {p['surface2']}; text-decoration: none; }}
QPushButton#Square:checked {{ border-color: {p['text']}; }}
QPushButton#PlayButton {{ background: {p['accent']}; padding: 0; }}
QPushButton#PlayButton:hover {{ background: {_mix(p['accent'], p['text'], 0.18)}; text-decoration: none; }}
QPushButton#IconButton {{ padding: 0; }}
QPushButton#IconButton:hover {{ background: {p['surface2']}; text-decoration: none; }}
QPushButton#IconButton:checked {{ background: {p['surface2']}; }}
QPushButton#TextToggle {{ font-size: 12px; padding: 2px 4px; color: {p['muted']}; }}
QPushButton#TextToggle:checked {{ color: {p['accent']}; text-decoration: underline; }}

/* text tabs (segmented choices) */
QPushButton#SegBtn {{ border-bottom: 1px solid transparent; padding: 3px 0; margin: 0; color: {p['muted']}; font-size: 13px; }}
QPushButton#SegBtn:hover {{ color: {p['text']}; text-decoration: none; }}
QPushButton#SegBtn:checked {{ color: {p['text']}; border-bottom: 1px solid {p['text']}; }}

/* ---------- inputs ---------- */
QLineEdit, QComboBox, QSpinBox {{ background: transparent; border: none; border-bottom: 1px solid {p['border']};
                       border-radius: 0; padding: 5px 2px; font-size: 13px; selection-background-color: {p['accent']};
                       selection-color: {p['on_accent']}; }}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{ border-bottom: 1px solid {p['accent']}; }}
QComboBox::drop-down {{ border: none; width: 20px; }}
QComboBox QAbstractItemView {{ background: {p['surface']}; border: 1px solid {p['border']};
                               selection-background-color: {p['surface2']}; selection-color: {p['text']}; padding: 2px; }}
QSpinBox::up-button, QSpinBox::down-button {{ width: 0; border: none; }}
QCheckBox {{ font-size: 13px; spacing: 10px; }}
QCheckBox::indicator {{ width: 14px; height: 14px; image: url("{c_off}"); }}
QCheckBox::indicator:checked {{ image: url("{c_on}"); }}

/* sliders */
QSlider::groove:horizontal {{ height: 2px; background: {p['border']}; }}
QSlider::sub-page:horizontal {{ background: {p['text']}; }}
QSlider::handle:horizontal {{ background: {p['text']}; width: 8px; height: 12px; margin: -5px 0; border-radius: 0; }}
QSlider::handle:horizontal:hover {{ background: {p['accent']}; }}
QProgressBar {{ background: {p['border']}; border: none; border-radius: 0; max-height: 2px; min-height: 2px; }}
QProgressBar::chunk {{ background: {p['accent']}; }}
#Scrubber::sub-page:horizontal {{ background: {p['accent']}; }}
#Scrubber::handle:horizontal {{ background: {p['accent']}; width: 3px; height: 14px; margin: -6px 0; }}

/* reader */
#Reader {{ background: transparent; border: none; selection-background-color: {p['accent']};
           selection-color: {p['on_accent']}; }}
#Reader[editing="true"] {{ background: {p['surface2']}; }}

/* scroll bars */
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {p['border']}; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {p['muted']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QScrollBar:horizontal {{ height: 0; }}

/* toast */
#Toast {{ background: {p['text']}; border: none; }}
#Toast QLabel {{ font-size: 13px; color: {p['surface']}; }}

QMenu {{ background: {p['surface']}; border: 1px solid {p['border']}; padding: 4px 0; }}
QMenu::item {{ padding: 6px 20px; }}
QMenu::item:selected {{ background: {p['surface2']}; }}
QMenu::separator {{ height: 1px; background: {p['border']}; margin: 4px 0; }}
"""
