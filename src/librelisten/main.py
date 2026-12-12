"""Start the Qt Quick application and its isolated reading profile."""

import argparse
import logging
import os
import sys
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QLockFile, QStandardPaths, Qt, QUrl
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWebEngineCore import QWebEngineUrlScheme
from PySide6.QtWebEngineQuick import QQuickWebEngineProfile, QtWebEngineQuick

from .controller import Controller
from .reader_view import CoverProvider, ReaderGuard, ReaderResources


def configure_qt():
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
    scheme = QWebEngineUrlScheme(b"librelisten")
    scheme.setSyntax(QWebEngineUrlScheme.Syntax.Host)
    scheme.setFlags(QWebEngineUrlScheme.Flag.SecureScheme)
    QWebEngineUrlScheme.registerScheme(scheme)
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    QtWebEngineQuick.initialize()


def create_window(controller: Controller, database: Path) -> QQmlApplicationEngine:
    engine = QQmlApplicationEngine()
    profile = QQuickWebEngineProfile(engine)
    guard = ReaderGuard(profile)
    handler = ReaderResources(controller, profile)
    profile.setUrlRequestInterceptor(guard)
    profile.installUrlSchemeHandler(b"librelisten", handler)

    engine.addImageProvider("covers", CoverProvider(database))
    engine.rootContext().setContextProperty("backend", controller)
    engine.rootContext().setContextProperty("readerProfile", profile)
    engine.load(QUrl.fromLocalFile(str(Path(__file__).with_name("ui") / "Main.qml")))
    return engine


def main():
    parser = argparse.ArgumentParser(prog="librelisten")
    parser.add_argument("--data-dir", type=Path, help="Use a separate local library and model directory.")
    options = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    configure_qt()
    app = QGuiApplication([])
    app.setApplicationName("LibreListen")
    app.setOrganizationName("LibreListen")
    font = QFont("Roboto")
    font.setPixelSize(15)
    font.setFamilies(["Roboto", "Adwaita Sans", "Segoe UI", "sans-serif"])
    app.setFont(font)

    raw = QStandardPaths.StandardLocation
    data = (options.data_dir or Path(QStandardPaths.writableLocation(raw.AppLocalDataLocation))).resolve()
    cache = data / "cache" if options.data_dir else Path(QStandardPaths.writableLocation(raw.CacheLocation))
    data.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(data / "library.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        logging.error("This LibreListen library is already open.")
        return 1

    database = data / "library.sqlite3"
    controller = Controller(database, data, cache, app)
    engine = create_window(controller, database)
    media = None
    try:
        if not engine.rootObjects():
            return 1
        if sys.platform.startswith("linux"):
            try:
                from .mpris import MediaControls
            except ImportError:
                logging.info("Desktop media controls are unavailable on this Qt build.")
            else:
                media = MediaControls(controller, engine.rootObjects()[0])
        return app.exec()
    finally:
        if media:
            media.close()
        controller.shutdown()
        lock.unlock()


if __name__ == "__main__":
    raise SystemExit(main())
