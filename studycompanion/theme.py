"""Colour themes and the Qt style sheet built from them."""
from __future__ import annotations

from PySide6.QtGui import QColor

PRESETS: dict[str, dict[str, str]] = {
    "Midnight Amber": {
        "bg": "#0b0d14", "surface": "#131726", "surface2": "#1b2034",
        "border": "#272d47", "text": "#ebe7df", "muted": "#8d92a8", "accent": "#e2893b",
    },
    "Deep Navy": {  # close to the original Study Companion look
        "bg": "#05060b", "surface": "#0b1240", "surface2": "#121b55",
        "border": "#1f2a6b", "text": "#f3f3f7", "muted": "#8f97c4", "accent": "#c96a1c",
    },
    "Forest Library": {
        "bg": "#0c1411", "surface": "#13201b", "surface2": "#1a2b24",
        "border": "#263b32", "text": "#e6ede8", "muted": "#8aa397", "accent": "#7cc79a",
    },
    "Lavender Dusk": {
        "bg": "#100e18", "surface": "#1a1626", "surface2": "#231e33",
        "border": "#332c49", "text": "#ece8f5", "muted": "#9a92b3", "accent": "#b59cff",
    },
    "Paper": {
        "bg": "#efe9de", "surface": "#faf7f1", "surface2": "#f1ebe0",
        "border": "#ddd3c2", "text": "#2a251f", "muted": "#7b7163", "accent": "#b4552a",
    },
}

DEFAULT_THEME = "Midnight Amber"
FONT_UI = '"Segoe UI Variable Text", "Segoe UI", "Inter", "Noto Sans", sans-serif'
FONT_DISPLAY = '"Georgia", "Cambria", "Noto Serif", serif'
FONT_MONO = '"Cascadia Mono", "Consolas", "JetBrains Mono", "DejaVu Sans Mono", monospace'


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
    p = dict(PRESETS.get(name, PRESETS[DEFAULT_THEME]))
    for k, v in (overrides or {}).items():
        if v and QColor(v).isValid():
            p[k] = v
    p["on_accent"] = "#15110c" if is_light(p["accent"]) or QColor(p["accent"]).lightnessF() > 0.45 else "#ffffff"
    p["accent_soft"] = _rgba(p["accent"], 0.16)
    p["accent_line"] = _rgba(p["accent"], 0.55)
    p["hover"] = _mix(p["surface2"], p["text"], 0.06)
    p["track"] = _mix(p["surface2"], p["text"], 0.10)
    p["highlight"] = _rgba(p["accent"], 0.30)
    p["spoken"] = _mix(p["muted"], p["bg"], 0.15)
    return p


def _toggle_svgs(p: dict[str, str]) -> tuple[str, str]:
    """Write the switch images for QCheckBox indicators; returns (off, on) paths usable in QSS."""
    import os
    import tempfile
    d = os.path.join(tempfile.gettempdir(), "study-companion-ui")
    os.makedirs(d, exist_ok=True)
    out = []
    for state, track, knob, cx in (("off", p["track"], p["muted"], 10), ("on", p["accent"], p["on_accent"], 26)):
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="36" height="20" viewBox="0 0 36 20">'
               f'<rect x="0.5" y="0.5" width="35" height="19" rx="9.5" fill="{track}" stroke="{p["border"]}"/>'
               f'<circle cx="{cx}" cy="10" r="7" fill="{knob}"/></svg>')
        path = os.path.join(d, f"toggle_{state}_{track.strip('#')}_{knob.strip('#')}.svg")
        with open(path, "w", encoding="utf-8") as f:
            f.write(svg)
        out.append(path.replace("\\", "/"))
    return out[0], out[1]


def stylesheet(p: dict[str, str]) -> str:
    t_off, t_on = _toggle_svgs(p)
    return f"""
* {{ font-family: {FONT_UI}; color: {p['text']}; outline: none; }}
QMainWindow, #Root {{ background: {p['bg']}; }}
QToolTip {{ background: {p['surface2']}; color: {p['text']}; border: 1px solid {p['border']};
            padding: 6px 8px; border-radius: 6px; }}

/* ---------- side rail ---------- */
#Rail {{ background: {p['bg']}; border-right: 1px solid {p['border']}; }}
#RailButton {{ background: transparent; border: none; border-radius: 12px; padding: 10px; }}
#RailButton:hover {{ background: {p['surface']}; }}
#RailButton:checked {{ background: {p['accent_soft']}; }}
#BrandMark {{ color: {p['accent']}; }}

/* ---------- typography ---------- */
#H1 {{ font-family: {FONT_DISPLAY}; font-size: 26px; font-weight: 600; }}
#H2 {{ font-family: {FONT_DISPLAY}; font-size: 19px; font-weight: 600; }}
#H3 {{ font-size: 13px; font-weight: 600; letter-spacing: 0.3px; }}
#Eyebrow {{ font-family: {FONT_MONO}; font-size: 11px; color: {p['muted']}; letter-spacing: 1px; }}
#Muted {{ color: {p['muted']}; font-size: 12px; }}
#Mono {{ font-family: {FONT_MONO}; font-size: 12px; color: {p['muted']}; }}
#BigReadout {{ font-family: {FONT_MONO}; font-size: 30px; font-weight: 600; color: {p['accent']}; }}
#TimerReadout {{ font-family: {FONT_MONO}; font-size: 40px; font-weight: 600; }}
#Fine {{ color: {p['muted']}; font-size: 11px; }}
#StatusPill {{ font-family: {FONT_MONO}; font-size: 11px; color: {p['muted']};
               background: {p['surface']}; border: 1px solid {p['border']}; border-radius: 11px; padding: 3px 10px; }}
#StatusPill[state="busy"] {{ color: {p['accent']}; border-color: {p['accent_line']}; }}

/* ---------- surfaces ---------- */
#Card {{ background: {p['surface']}; border: 1px solid {p['border']}; border-radius: 16px; }}
#SubCard {{ background: {p['surface2']}; border: 1px solid {p['border']}; border-radius: 12px; }}
#Callout {{ background: {p['bg']}; border: 1px solid {p['border']}; border-left: 3px solid {p['accent']};
            border-radius: 10px; padding: 10px 12px; font-size: 12px; }}
#Divider {{ background: {p['border']}; max-height: 1px; min-height: 1px; }}
#EmptyState {{ color: {p['muted']}; font-size: 13px; }}

/* ---------- buttons ---------- */
QPushButton {{ background: {p['surface2']}; border: 1px solid {p['border']}; border-radius: 10px;
               padding: 8px 14px; font-size: 13px; }}
QPushButton:hover {{ background: {p['hover']}; }}
QPushButton:pressed {{ background: {p['track']}; }}
QPushButton:disabled {{ color: {p['muted']}; }}
QPushButton#Primary {{ background: {p['accent']}; color: {p['on_accent']}; border: none; font-weight: 600; }}
QPushButton#Primary:hover {{ background: {_mix(p['accent'], '#ffffff', 0.12)}; }}
QPushButton#Ghost {{ background: transparent; border: 1px solid transparent; }}
QPushButton#Ghost:hover {{ background: {p['surface2']}; }}
QPushButton#Danger:hover {{ border-color: #d9534f; color: #ff8b85; }}
QPushButton#IconButton {{ background: {p['surface2']}; border: 1px solid {p['border']}; border-radius: 12px; padding: 0; }}
QPushButton#IconButton:hover {{ background: {p['hover']}; }}
QPushButton#IconButton:checked {{ border-color: {p['accent']}; background: {p['accent_soft']}; }}
QPushButton#PlayButton {{ background: {p['accent']}; border: none; border-radius: 28px; padding: 0; }}
QPushButton#PlayButton:hover {{ background: {_mix(p['accent'], '#ffffff', 0.12)}; }}
QPushButton#Toggle {{ font-family: {FONT_MONO}; font-size: 11px; border-radius: 13px; padding: 4px 14px;
                      background: transparent; color: {p['muted']}; }}
QPushButton#Toggle:checked {{ background: {p['accent']}; color: {p['on_accent']}; border-color: {p['accent']}; font-weight: 600; }}
QPushButton#Chip {{ border-radius: 14px; padding: 5px 12px; font-size: 12px; background: transparent; }}
QPushButton#Chip:checked {{ background: {p['accent_soft']}; border-color: {p['accent']}; color: {p['accent']}; }}

/* segmented control */
#Segmented {{ background: {p['bg']}; border: 1px solid {p['border']}; border-radius: 12px; }}
#Segmented QPushButton {{ background: transparent; border: none; border-radius: 9px; padding: 7px 10px;
                          color: {p['muted']}; font-size: 12px; }}
#Segmented QPushButton:checked {{ background: {p['surface2']}; color: {p['text']}; font-weight: 600; }}

/* preset / mode cards */
QPushButton#PresetCard {{ background: {p['surface2']}; border: 1px solid {p['border']}; border-radius: 12px;
                          padding: 8px 6px; text-align: center; }}
QPushButton#PresetCard:hover {{ background: {p['hover']}; }}
QPushButton#PresetCard:checked {{ border: 1px solid {p['accent']}; background: {p['accent_soft']}; }}

/* ---------- inputs ---------- */
QLineEdit, QComboBox, QSpinBox {{ background: {p['bg']}; border: 1px solid {p['border']}; border-radius: 10px;
                       padding: 7px 10px; font-size: 13px; selection-background-color: {p['accent']}; }}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{ border-color: {p['accent']}; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox QAbstractItemView {{ background: {p['surface2']}; border: 1px solid {p['border']};
                               selection-background-color: {p['accent_soft']}; selection-color: {p['text']}; padding: 4px; }}
QSpinBox::up-button, QSpinBox::down-button {{ width: 0; border: none; }}
QCheckBox {{ font-size: 13px; spacing: 10px; }}
QCheckBox::indicator {{ width: 36px; height: 20px; image: url("{t_off}"); }}
QCheckBox::indicator:checked {{ image: url("{t_on}"); }}

/* sliders */
QSlider::groove:horizontal {{ height: 4px; background: {p['track']}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {p['accent']}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {p['text']}; width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; }}
QSlider::handle:horizontal:hover {{ background: {p['accent']}; }}
QProgressBar {{ background: {p['track']}; border: none; border-radius: 3px; max-height: 6px; }}
QProgressBar::chunk {{ background: {p['accent']}; border-radius: 3px; }}

/* reader */
#Reader {{ background: transparent; border: none; selection-background-color: {p['accent_soft']};
           selection-color: {p['text']}; }}
#Reader[editing="true"] {{ background: {p['bg']}; border: 1px dashed {p['border']}; border-radius: 12px; }}

/* lists */
QListWidget {{ background: transparent; border: none; }}
QListWidget::item {{ border-radius: 12px; }}
QListWidget::item:selected {{ background: transparent; }}

/* scroll bars */
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {p['track']}; border-radius: 3px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {p['muted']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QScrollBar:horizontal {{ height: 0; }}

/* toast */
#Toast {{ background: {p['surface2']}; border: 1px solid {p['accent_line']}; border-radius: 12px; }}
#Toast QLabel {{ font-size: 13px; }}

QMenu {{ background: {p['surface2']}; border: 1px solid {p['border']}; border-radius: 10px; padding: 6px; }}
QMenu::item {{ padding: 7px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {p['accent_soft']}; }}
QMenu::separator {{ height: 1px; background: {p['border']}; margin: 4px 8px; }}
"""
