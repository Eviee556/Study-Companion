"""Offline OCR.

On Windows the built-in Windows.Media.Ocr engine is used (the same engine the Snipping Tool
uses for "Text actions"). Everywhere else, or if it is unavailable, RapidOCR (ONNX, bundled
models, no internet) is used. Both run in a background thread.
"""
from __future__ import annotations

import statistics
import sys
import threading
import traceback

import numpy as np
from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, Signal
from PySide6.QtGui import QImage

from .text import reflow

_rapid = None
_rapid_lock = threading.Lock()


def qimage_to_rgb(img: QImage) -> np.ndarray:
    q = img.convertToFormat(QImage.Format_RGB888)
    w, h, bpl = q.width(), q.height(), q.bytesPerLine()
    arr = np.frombuffer(q.constBits(), np.uint8, count=bpl * h).reshape(h, bpl)
    return arr[:, : w * 3].reshape(h, w, 3).copy()


def _scaled(img: QImage, factor: float) -> QImage:
    if abs(factor - 1.0) < 0.05:
        return img
    return img.scaled(int(img.width() * factor), int(img.height() * factor),
                      Qt.KeepAspectRatio, Qt.SmoothTransformation)


# ---------------------------------------------------------------- RapidOCR
def _get_rapid():
    global _rapid
    with _rapid_lock:
        if _rapid is None:
            from rapidocr_onnxruntime import RapidOCR
            _rapid = RapidOCR()
        return _rapid


def _lines_from_boxes(result) -> str:
    """Rebuild reading order (lines -> paragraphs) from detected boxes."""
    items = []
    for box, text, _score in result or []:
        ys = [pt[1] for pt in box]
        xs = [pt[0] for pt in box]
        items.append({"x": min(xs), "top": min(ys), "bottom": max(ys), "text": text.strip()})
    if not items:
        return ""
    heights = [it["bottom"] - it["top"] for it in items]
    med_h = statistics.median(heights) or 1
    items.sort(key=lambda it: (it["top"] + it["bottom"]) / 2)
    lines: list[list[dict]] = []
    for it in items:
        cy = (it["top"] + it["bottom"]) / 2
        if lines:
            last = lines[-1]
            lcy = sum((x["top"] + x["bottom"]) / 2 for x in last) / len(last)
            if abs(cy - lcy) < med_h * 0.55:
                last.append(it)
                continue
        lines.append([it])
    out = []
    prev_bottom = None
    for ln in lines:
        ln.sort(key=lambda it: it["x"])
        top = min(i["top"] for i in ln)
        if prev_bottom is not None and top - prev_bottom > med_h * 0.9:
            out.append("")  # paragraph gap
        out.append(" ".join(i["text"] for i in ln))
        prev_bottom = max(i["bottom"] for i in ln)
    return "\n".join(out)


def ocr_rapid(img: QImage) -> str:
    eng = _get_rapid()
    result, _ = eng(qimage_to_rgb(img))
    if result:
        # The recogniser is most reliable (esp. word spacing) with ~36 px tall lines.
        med = statistics.median(max(p[1] for p in b) - min(p[1] for p in b) for b, _t, _s in result)
        factor = max(0.6, min(3.0, 36.0 / max(med, 1)))
        if abs(factor - 1) > 0.25 and img.width() * factor < 6000:
            r2, _ = eng(qimage_to_rgb(_scaled(img, factor)))
            if r2:
                result = r2
    return _lines_from_boxes(result)


def rapid_available() -> bool:
    import importlib.util
    try:
        return importlib.util.find_spec("rapidocr_onnxruntime") is not None
    except Exception:
        return False


# ---------------------------------------------------------------- Windows OCR
def windows_ocr_available() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import importlib.util
        return importlib.util.find_spec("winrt.windows.media.ocr") is not None
    except Exception:
        return False


def ocr_windows(img: QImage) -> str:
    import asyncio

    from winrt.windows.graphics.imaging import BitmapAlphaMode, BitmapPixelFormat, SoftwareBitmap
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage.streams import DataWriter

    # Windows OCR has a max dimension; it also likes larger text.
    max_dim = OcrEngine.max_image_dimension
    q = img
    if q.height() < 400:
        q = _scaled(q, 2.0)
    if max(q.width(), q.height()) > max_dim:
        q = q.scaled(max_dim, max_dim, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    q = q.convertToFormat(QImage.Format_RGBA8888_Premultiplied)
    # BGRA8 expected
    arr = np.frombuffer(q.constBits(), np.uint8, count=q.bytesPerLine() * q.height())
    arr = arr.reshape(q.height(), q.bytesPerLine())[:, : q.width() * 4].reshape(q.height(), q.width(), 4)
    bgra = arr[:, :, [2, 1, 0, 3]].copy()

    async def run() -> str:
        engine = OcrEngine.try_create_from_user_profile_languages()
        if engine is None:
            try:
                from winrt.windows.globalization import Language
                engine = OcrEngine.try_create_from_language(Language("en-US"))
            except Exception:
                engine = None
        if engine is None:
            raise RuntimeError("No Windows OCR language installed. Add English in Windows Settings → "
                               "Time & language → Language & region (include 'Optical character recognition').")
        writer = DataWriter()
        writer.write_bytes(bgra.tobytes())
        bmp = SoftwareBitmap.create_copy_from_buffer(
            writer.detach_buffer(), BitmapPixelFormat.BGRA8, q.width(), q.height(), BitmapAlphaMode.PREMULTIPLIED)
        res = await engine.recognize_async(bmp)
        lines = list(res.lines)
        if not lines:
            return ""
        # Insert paragraph gaps from line geometry.
        rects = []
        for ln in lines:
            ws = list(ln.words)
            if ws:
                tops = [w.bounding_rect.y for w in ws]
                bots = [w.bounding_rect.y + w.bounding_rect.height for w in ws]
                rects.append((min(tops), max(bots)))
            else:
                rects.append((0, 0))
        med = statistics.median([b - t for t, b in rects]) or 1
        out = []
        prev = None
        for ln, (t, b) in zip(lines, rects):
            if prev is not None and t - prev > med * 0.9:
                out.append("")
            out.append(ln.text)
            prev = b
        return "\n".join(out)

    return asyncio.run(run())


# ---------------------------------------------------------------- job runner
class _Signals(QObject):
    done = Signal(str, str, str)      # text, engine name, tag
    failed = Signal(str, str)


class _Job(QRunnable):
    def __init__(self, img: QImage, engine: str, do_reflow: bool, tag: str):
        super().__init__()
        self.tag = tag
        self.img = img.copy()
        self.engine = engine
        self.do_reflow = do_reflow
        self.signals = _Signals()

    def run(self):
        try:
            text, used = "", ""
            win_error = None
            use_win = windows_ocr_available() and not (self.engine == "rapid" and rapid_available())
            if use_win:
                try:
                    text, used = ocr_windows(self.img), "Windows OCR"
                except Exception as e:
                    traceback.print_exc()
                    win_error = e
            if not text.strip():
                if rapid_available():
                    text, used = ocr_rapid(self.img), "RapidOCR"
                elif win_error is not None:
                    raise win_error
                elif not use_win:
                    ocr_rapid(self.img)  # raises a clear "no engine available" error
            if self.do_reflow:
                text = reflow(text)
            self.signals.done.emit(text, used, self.tag)
        except Exception as e:  # pragma: no cover - surfaced to the UI
            traceback.print_exc()
            self.signals.failed.emit(str(e), self.tag)


class OcrService(QObject):
    finished = Signal(str, str, str)   # text, engine, tag
    failed = Signal(str, str)          # message, tag
    busy = Signal(bool)

    def __init__(self):
        super().__init__()
        self.pool = QThreadPool.globalInstance()
        self._running = 0
        self._jobs: set = set()   # keep signal objects alive until delivered

    def warm_up(self):
        """Load the RapidOCR model in the background so the first snip is fast."""
        if windows_ocr_available() or not rapid_available():
            return

        class W(QRunnable):
            def run(self):
                try:
                    _get_rapid()
                except Exception:
                    traceback.print_exc()
        self.pool.start(W())

    def recognize(self, img: QImage, engine: str = "auto", do_reflow: bool = True, tag: str = ""):
        job = _Job(img, engine, do_reflow, tag)
        self._jobs.add(job.signals)
        job.signals.done.connect(self._done)
        job.signals.failed.connect(self._failed)
        self._running += 1
        self.busy.emit(True)
        self.pool.start(job)

    def _done(self, text, used, tag):
        self._release()
        self.finished.emit(text, used, tag)

    def _failed(self, msg, tag):
        self._release()
        self.failed.emit(msg, tag)

    def _release(self):
        sig = self.sender()
        self._jobs.discard(sig)
        self._running -= 1
        self.busy.emit(self._running > 0)
