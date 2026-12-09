# PyInstaller build spec:  pyinstaller --noconfirm StudyCompanion.spec
import sys
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

import importlib.util

datas = [("assets/icon.png", "assets")]
hidden = []
if importlib.util.find_spec("rapidocr_onnxruntime"):   # optional fallback OCR
    datas += collect_data_files("rapidocr_onnxruntime")
    hidden += collect_submodules("rapidocr_onnxruntime")
if sys.platform == "win32":
    hidden += collect_submodules("winrt")

a = Analysis(
    ["run.py"],
    datas=datas,
    hiddenimports=hidden + ["PySide6.QtTextToSpeech", "PySide6.QtMultimedia", "PySide6.QtSvg", "PySide6.QtNetwork"],
    excludes=["tkinter", "matplotlib", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets",
              "PySide6.Qt3DCore", "PySide6.QtQuick3D", "PySide6.QtCharts", "PySide6.QtDataVisualization",
              "PySide6.QtPdf", "PySide6.QtQuick", "PySide6.QtQuickWidgets", "PySide6.QtOpenGL"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="Study Companion",
    icon="assets/icon.ico",
    console=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Study Companion")
