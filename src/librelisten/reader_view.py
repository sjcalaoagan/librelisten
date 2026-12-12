"""Qt WebEngine resource boundary for a single local reader chapter."""

from html import escape
from contextlib import closing
from pathlib import Path
import re
import sqlite3

from PySide6.QtCore import QByteArray, QBuffer, QFile, QIODevice, Qt, QSize
from PySide6.QtGui import QImage, QImageReader
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtWebEngineCore import QWebEngineUrlRequestInterceptor, QWebEngineUrlSchemeHandler


RESOURCES = Path(__file__).with_name("reader")
STYLES = (RESOURCES / "chapter.css").read_bytes()
SCRIPT = (RESOURCES / "chapter.js").read_bytes()
CSP = "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self'; base-uri 'none'; form-action 'none'"


class ReaderGuard(QWebEngineUrlRequestInterceptor):
    def interceptRequest(self, info):
        url = info.requestUrl()
        if url.scheme() != "librelisten" or url.host() != "reader":
            info.block(True)


class ReaderResources(QWebEngineUrlSchemeHandler):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller

    def requestStarted(self, job):
        path = job.requestUrl().path()
        if path == "/qwebchannel.js":
            buffer = QFile(":/qtwebchannel/qwebchannel.js", job)
            mime = "application/javascript"
        else:
            value = self.resource(path)
            if value is None:
                job.fail(job.Error.UrlNotFound)
                return
            mime, data = value
            buffer = QBuffer(job)
            buffer.setData(QByteArray(data))
        if buffer.open(QIODevice.OpenModeFlag.ReadOnly):
            job.reply(QByteArray(mime.encode()), buffer)
        else:
            job.fail(job.Error.RequestFailed)

    def resource(self, path: str):
        if path == "/chapter.css":
            return "text/css", STYLES
        if path == "/chapter.js":
            return "application/javascript", SCRIPT
        controller = self.controller
        if not controller.book:
            return None
        if path == f"/chapter/{controller.epoch}":
            chapter = controller.chapters[controller.chapter_index]
            title = escape(chapter.title)
            label = f"Chapter {controller.chapter_index + 1}" if len(controller.chapters) > 1 else ""
            markup = (
                f'<!doctype html><html lang="en" data-epoch="{controller.epoch}"><head>'
                '<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
                f'<meta http-equiv="Content-Security-Policy" content="{CSP}">'
                f'<title>{title}</title><link rel="stylesheet" href="/chapter.css">'
                '<script defer src="/qwebchannel.js"></script><script defer src="/chapter.js"></script>'
                f'</head><body><main><header><p class="chapter-label">{label}</p><h1>{title}</h1></header>'
                f'<article>{chapter.html}</article></main></body></html>'
            )
            return "text/html; charset=utf-8", markup.encode()
        match = re.fullmatch(r"/asset/([0-9a-f]{64})", path)
        if match:
            row = controller.library.asset(controller.book["id"], match[1])
            if row:
                return row["mime"], row["content"]
        return None


class CoverProvider(QQuickImageProvider):
    def __init__(self, database: Path):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.database = database

    def requestImage(self, identifier: str, size: QSize, requestedSize: QSize):
        image = QImage()
        match = re.fullmatch(r"([0-9]{1,18})/([0-9a-f]{64})", identifier)
        if match:
            uri = self.database.resolve().as_uri() + "?mode=ro"
            with closing(sqlite3.connect(uri, uri=True)) as database:
                row = database.execute(
                    "SELECT content FROM assets JOIN books ON book=books.id AND digest=cover WHERE books.id=? AND digest=?",
                    (int(match[1]), match[2]),
                ).fetchone()
            if row:
                buffer = QBuffer()
                buffer.setData(QByteArray(row[0]))
                buffer.open(QIODevice.OpenModeFlag.ReadOnly)
                decoder = QImageReader(buffer)
                original = decoder.size()
                if original.isValid() and requestedSize.isValid() and not requestedSize.isEmpty():
                    target = original.scaled(requestedSize, Qt.AspectRatioMode.KeepAspectRatioByExpanding)
                    if target.width() > 1024 or target.height() > 1024:
                        target = target.scaled(1024, 1024, Qt.AspectRatioMode.KeepAspectRatio)
                    if target.width() < original.width() or target.height() < original.height():
                        decoder.setScaledSize(target.expandedTo(QSize(1, 1)))
                image = decoder.read()
        size.setWidth(image.width())
        size.setHeight(image.height())
        return image
