"""Start the Qt Quick application and its isolated reading profile."""

import argparse
from contextlib import nullcontext
from importlib.metadata import version
import logging
from logging.handlers import RotatingFileHandler
import os
import sqlite3
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QCoreApplication, QLockFile, QObject, QStandardPaths, QTimer, Qt, QUrl
from PySide6.QtGui import QFont, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWebEngineCore import QWebEngineUrlScheme
from PySide6.QtWebEngineQuick import QQuickWebEngineProfile, QtWebEngineQuick
from PySide6.QtWidgets import QApplication, QMessageBox

from .controller import Controller
from .reader_view import CoverProvider, ReaderGuard, ReaderResources


UI_DIR = Path(__file__).with_name("ui")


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
    engine.load(QUrl.fromLocalFile(str(UI_DIR / "Main.qml")))
    return engine


def check_installation(app, controller, window):
    """Exercise the normal desktop entry point and Chromium bridge with a temporary book."""
    controller.pasteText("Installation check", "LibreListen can open a local chapter.")
    poll = QTimer(app, interval=50)

    def ready():
        view = window.findChild(QObject, "chapterWebView")
        if view is not None and view.property("ready"):
            logging.info("Installation check passed. The reader opened a local chapter.")
            poll.stop()
            app.exit(0)

    def timed_out():
        logging.error("Installation check failed. Qt WebEngine did not open the local chapter.")
        app.exit(2)

    poll.timeout.connect(ready)
    poll.start()
    timeout = QTimer(app, interval=15_000, singleShot=True)
    timeout.timeout.connect(timed_out)
    timeout.start()
    result = app.exec()
    timeout.stop()
    poll.stop()
    return result


def run_application(app, data, cache, checking):
    controller = engine = media = log_file = None
    diagnostic = "Check the library folder permissions and available disk space."

    def startup_error(message):
        logging.error("%s", message)
        if not checking:
            QMessageBox.critical(None, "LibreListen could not start", message)
        return 1

    lock = QLockFile(str(data / "library.lock"))
    lock.setStaleLockTime(0)
    try:
        data.mkdir(parents=True, exist_ok=True)
        if not lock.tryLock(0):
            if lock.error() == QLockFile.LockError.LockFailedError:
                return startup_error("This LibreListen library is already open. Close the other window or use a different data folder.")
            return startup_error(f"Could not lock the library folder. {diagnostic}")
        if not checking:
            try:
                log_file = RotatingFileHandler(data / "librelisten.log", maxBytes=512 * 1024,
                                               backupCount=1, encoding="utf-8")
            except OSError:
                logging.warning("Could not create the diagnostic log.")
            else:
                log_file.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
                logging.getLogger().addHandler(log_file)
        database = data / "library.sqlite3"
        controller = Controller(database, data, cache, app)
        if checking:
            controller.setSetting("onboarded", True)
        engine = create_window(controller, database)
        if not engine.rootObjects():
            return startup_error("The application interface could not load. Reinstall LibreListen and check the diagnostic log in the data folder.")
        if checking:
            return check_installation(app, controller, engine.rootObjects()[0])
        if sys.platform.startswith("linux"):
            try:
                from .mpris import MediaControls
            except ImportError:
                logging.info("Desktop media controls are unavailable on this Qt build.")
            else:
                media = MediaControls(controller, engine.rootObjects()[0])
        controller.release_updates.start()
        return app.exec()
    except (OSError, sqlite3.Error):
        return startup_error(f"Could not open the LibreListen library or cache. {diagnostic}")
    finally:
        if media:
            media.close()
        if controller:
            controller.shutdown()
        if log_file:
            logging.getLogger().removeHandler(log_file)
            log_file.close()
        lock.unlock()


def main():
    parser = argparse.ArgumentParser(prog="librelisten")
    parser.add_argument("--version", action="version", version=f"LibreListen {version('librelisten')}")
    parser.add_argument("--data-dir", type=Path, help="Use a separate local library and model directory.")
    parser.add_argument("--check-installation", action="store_true", help="Open a temporary local chapter to check the installed app.")
    options = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s",
                        handlers=[logging.StreamHandler()] if sys.stderr else [])
    configure_qt()
    app = QApplication([])
    app.setApplicationName("LibreListen")
    app.setOrganizationName("LibreListen")
    app.setDesktopFileName("io.github.librelisten.LibreListen")
    app.setWindowIcon(QIcon(str(UI_DIR / "logo.png")))
    font = QFont("Roboto")
    font.setPixelSize(15)
    font.setFamilies(["Roboto", "Adwaita Sans", "Segoe UI", "sans-serif"])
    app.setFont(font)

    raw = QStandardPaths.StandardLocation
    temporary = TemporaryDirectory(prefix="librelisten-check-") if options.check_installation else nullcontext()
    with temporary as check_dir:
        custom = Path(check_dir) if check_dir else options.data_dir
        data = (custom or Path(QStandardPaths.writableLocation(raw.AppLocalDataLocation))).resolve()
        cache = data / "cache" if custom else Path(QStandardPaths.writableLocation(raw.CacheLocation))
        return run_application(app, data, cache, options.check_installation)


if __name__ == "__main__":
    raise SystemExit(main())
