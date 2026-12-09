"""Regenerate assets/icon.png and assets/icon.ico from the in-code brand mark."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter

from studycompanion.brand import paint_mark

app = QGuiApplication([])
out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
os.makedirs(out, exist_ok=True)
img = QImage(256, 256, QImage.Format_ARGB32)
img.fill(Qt.transparent)
p = QPainter(img)
paint_mark(p, 256)
p.end()
img.save(os.path.join(out, "icon.png"))
print("ico:", img.save(os.path.join(out, "icon.ico"), "ICO"))
