"""Entry point."""
from __future__ import annotations

import os
import sys


def _install_crash_log():
    """Write errors to a log file instead of letting the windowed app vanish silently."""
    import faulthandler
    import traceback
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    folder = os.path.join(base, "StudyCompanion")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "crash.log")
    try:
        log = open(path, "a", encoding="utf-8", buffering=1)
    except OSError:
        return
    faulthandler.enable(log)   # native crashes
    if sys.stderr is None:     # windowed build has no console
        sys.stderr = log
    if sys.stdout is None:
        sys.stdout = log

    def hook(exc_type, exc, tb):
        import time
        log.write(f"\n--- {time.strftime('%Y-%m-%d %H:%M:%S')} ---\n")
        traceback.print_exception(exc_type, exc, tb, file=log)
        # keep running: an error in one button shouldn't close the app
    sys.excepthook = hook


def main() -> int:
    if sys.platform == "win32":
        try:  # own taskbar group + icon instead of python.exe's
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("StudyCompanion.App.2")
        except Exception:
            pass
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
    _install_crash_log()

    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtNetwork import QLocalServer, QLocalSocket
    from PySide6.QtWidgets import QApplication

    from . import APP_NAME
    from .brand import app_icon
    from .main_window import MainWindow

    if "--ocr-test" in sys.argv:  # diagnostics: python run.py --ocr-test image.png
        from PySide6.QtGui import QImage
        from .ocr import ocr_rapid, ocr_windows, windows_ocr_available
        from .text import reflow
        app = QGuiApplication(sys.argv)  # noqa: F841  (needed for QImage)
        img = QImage(sys.argv[sys.argv.index("--ocr-test") + 1])
        print("windows ocr available:", windows_ocr_available())
        print(reflow(ocr_windows(img) if windows_ocr_available() else ocr_rapid(img)))
        return 0

    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("StudyCompanion")
    app.setWindowIcon(app_icon())
    app.setQuitOnLastWindowClosed(False)

    # single instance: a second launch just brings the first window forward
    key = "StudyCompanion-single-instance"
    sock = QLocalSocket()
    sock.connectToServer(key)
    if sock.waitForConnected(300):
        sock.write(b"show")
        sock.waitForBytesWritten(300)
        return 0
    QLocalServer.removeServer(key)
    server = QLocalServer()
    server.listen(key)

    win = MainWindow(app)
    server.newConnection.connect(lambda: (server.nextPendingConnection(), win.show_window()))
    if "--minimized" not in sys.argv:
        win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
