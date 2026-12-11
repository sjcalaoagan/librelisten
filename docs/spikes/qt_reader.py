"""Phase 0 probe for a Qt Quick chapter, its narrow bridge, and PCM seeking."""

from pathlib import Path
from tempfile import TemporaryDirectory
import wave

from PySide6.QtCore import QByteArray, QBuffer, QCoreApplication, QFile, QIODevice, QObject, Qt, QTimer, QUrl, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWebEngineCore import QWebEngineUrlRequestInterceptor, QWebEngineUrlScheme, QWebEngineUrlSchemeHandler
from PySide6.QtWebEngineQuick import QQuickWebEngineProfile, QtWebEngineQuick


CHAPTER = b"""<!doctype html><meta charset="utf-8"><title>Test chapter</title>
<script src="/qwebchannel.js"></script>
<h1>Chapter</h1><p id="s1">Stable anchor.</p>
<img src="https://example.invalid/must-be-blocked.png" alt="">
<script>
  new QWebChannel(qt.webChannelTransport, channel => {
    channel.objects.reader.passage(document.querySelector("p").id);
  });
</script>"""

WINDOW = b"""
import QtQuick
import QtWebEngine
import QtWebChannel

Window {
    visible: true
    width: 520
    height: 260

    QtObject {
        id: readerBridge
        WebChannel.id: "reader"
        function passage(anchor) { bridge.passage(anchor) }
    }

    WebChannel {
        id: readerChannel
        registeredObjects: [readerBridge]
    }

    function verifyHighlight() {
        reader.runJavaScript("document.querySelector('#s1').className = 'spoken'", value => bridge.highlighted(value))
    }

    WebEngineView {
        id: reader
        anchors.fill: parent
        profile: readerProfile
        webChannel: readerChannel
        webChannelWorld: 0
        url: "librelisten://book/chapter"
    }
}
"""


class ChapterHandler(QWebEngineUrlSchemeHandler):
    def requestStarted(self, job):
        if job.requestUrl().path() == "/qwebchannel.js":
            content = QFile(":/qtwebchannel/qwebchannel.js", job)
            mime = b"application/javascript"
        else:
            content = QBuffer(job)
            content.setData(QByteArray(CHAPTER))
            mime = b"text/html"
        assert content.open(QIODevice.OpenModeFlag.ReadOnly)
        job.reply(QByteArray(mime), content)


class Guard(QWebEngineUrlRequestInterceptor):
    def __init__(self, evidence, parent):
        super().__init__(parent)
        self.evidence = evidence

    def interceptRequest(self, info):
        url = info.requestUrl()
        allowed = url.scheme() == "librelisten" and url.host() == "book"
        if not allowed:
            if url.host() == "example.invalid":
                self.evidence["external_blocked"] = True
            info.block(True)


class Bridge(QObject):
    def __init__(self, engine, evidence):
        super().__init__(engine)
        self.engine = engine
        self.evidence = evidence

    @Slot(str)
    def passage(self, anchor):
        assert anchor == "s1"
        self.evidence["dom_to_qt"] = anchor
        self.engine.rootObjects()[0].verifyHighlight()

    @Slot(str)
    def highlighted(self, marker):
        self.evidence["qt_to_dom"] = marker


def check():
    scheme = QWebEngineUrlScheme(b"librelisten")
    scheme.setSyntax(QWebEngineUrlScheme.Syntax.Host)
    scheme.setFlags(QWebEngineUrlScheme.Flag.SecureScheme)
    QWebEngineUrlScheme.registerScheme(scheme)
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    QtWebEngineQuick.initialize()

    app = QGuiApplication([])
    evidence = {}
    profile = QQuickWebEngineProfile(app)
    guard = Guard(evidence, profile)
    handler = ChapterHandler(profile)
    profile.setUrlRequestInterceptor(guard)
    profile.installUrlSchemeHandler(b"librelisten", handler)
    engine = QQmlApplicationEngine()
    bridge = Bridge(engine, evidence)
    engine.rootContext().setContextProperty("readerProfile", profile)
    engine.rootContext().setContextProperty("bridge", bridge)
    engine.loadData(WINDOW)
    assert engine.rootObjects(), "Qt Quick test window failed to load"

    player = QMediaPlayer()
    output = QAudioOutput()
    output.setMuted(True)
    player.setAudioOutput(output)

    def verify_audio(status):
        if status == QMediaPlayer.MediaStatus.LoadedMedia:
            player.setPlaybackRate(1.5)
            player.setPosition(600)
            evidence.update(duration_ms=player.duration(), seekable=player.isSeekable(),
                            seek_ms=player.position(), rate=player.playbackRate())

    player.mediaStatusChanged.connect(verify_audio)
    with TemporaryDirectory() as directory:
        sample = Path(directory) / "silence.wav"
        with wave.open(str(sample), "wb") as stream:
            stream.setparams((1, 2, 24000, 0, "NONE", "uncompressed"))
            stream.writeframes(bytes(2 * 48000))
        player.setSource(QUrl.fromLocalFile(str(sample)))
        QTimer.singleShot(6500, app.quit)
        app.exec()
        player.setSource(QUrl())

    print(app.platformName(), evidence, flush=True)
    assert evidence == {
        "external_blocked": True, "dom_to_qt": "s1", "qt_to_dom": "spoken",
        "duration_ms": 2000, "seekable": True, "seek_ms": 600, "rate": 1.5,
    }


if __name__ == "__main__":
    check()
