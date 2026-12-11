"""Exercise the real Wayland shell and reader, optionally with real Kokoro audio."""

import argparse
from contextlib import ExitStack
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from PySide6.QtCore import QEventLoop, QMetaObject, QObject, QPointF, Qt, QTimer, QUrl, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlComponent
from PySide6.QtTest import QTest

from librelisten.controller import Controller
from librelisten.main import configure_qt, create_window


def until(predicate, label, timeout=8):
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        value = predicate()
        if value:
            return value
        wait = QEventLoop()
        QTimer.singleShot(30, wait.quit)
        wait.exec()
    raise AssertionError(label() if callable(label) else label)


class Result(QObject):
    value = None

    @Slot(str)
    def receive(self, value):
        self.value = json.loads(value)


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    configure_qt()
    app = QGuiApplication([])
    with ExitStack() as cleanup:
        home = Path(cleanup.enter_context(TemporaryDirectory(prefix="librelisten-smoke-")))
        controller = Controller(home / "library.sqlite3", home, home / "cache", app)
        cleanup.callback(controller.shutdown)
        controller.setSetting("onboarded", True)
        controller.setSetting("volume", 0)
        engine = create_window(controller, home / "library.sqlite3")
        assert engine.rootObjects(), "The normal QML entry point failed."
        window = engine.rootObjects()[0]
        cleanup.callback(window.close)
        window.setProperty("minimumWidth", 1024)
        window.setProperty("maximumWidth", 1024)
        window.setProperty("minimumHeight", 768)
        window.setProperty("maximumHeight", 768)
        window.resize(1024, 768)
        messages = []
        controller.message.connect(messages.append)

        def screenshot(name):
            if args.screenshots:
                args.screenshots.mkdir(exist_ok=True, parents=True)
                QTest.qWait(200)
                assert window.grabWindow().save(str(args.screenshots / f"{name}.png"))

        def click(control):
            assert QMetaObject.invokeMethod(control, "click"), control.objectName()

        def find_item(item, name):
            if item.objectName() == name:
                return item
            if item.objectName() == "chapterWebView":
                return None
            for child in item.childItems():
                found = find_item(child, name)
                if found:
                    return found
            return None

        def control(name):
            return until(lambda: window.findChild(QObject, name) or find_item(window.contentItem(), name),
                         f"Missing control: {name}")

        screenshot("home")
        paste = window.findChild(QObject, "pasteDialog")
        assert QMetaObject.invokeMethod(paste, "open")
        text = window.findChild(QObject, "pasteText")
        title = window.findChild(QObject, "pasteTitle")
        title.setProperty("text", "Pasted chapter")
        text.setProperty("text", "The shore is quiet. A pale lamp glows.\n\nThe sun rises over the harbor.")
        click(window.findChild(QObject, "openPastedText"))
        until(lambda: window.property("screen") == "Reader", "Paste action did not open the reader")
        assert controller.books[0]["format"] == "Pasted text"
        pasted_id = controller.currentBook["id"]
        assert not paste.property("visible")
        reader = until(lambda: window.findChild(QObject, "chapterWebView"), "Reader view missing")
        until(lambda: reader.property("ready"), f"Reader WebChannel did not load: {messages}")

        sink = Result()
        component = QQmlComponent(engine)
        component.setData(b"""import QtQuick
QtObject {
    required property var targetView
    required property var sink
    property string expression
    function execute() {
        targetView.runJavaScript(expression, value => sink.receive(value))
    }
}
""", QUrl())
        probe = component.createWithInitialProperties({"targetView": reader, "sink": sink})
        assert probe is not None, component.errorString()

        def dom(expression):
            sink.value = None
            probe.setProperty("expression", "JSON.stringify(" + expression + ")")
            assert QMetaObject.invokeMethod(probe, "execute")
            until(lambda: sink.value is not None, "Waiting for JavaScript result")
            return sink.value

        assert "The shore is quiet." in dom("document.body.innerText")
        controller.setSetting("paper", "sepia")
        assert until(lambda: dom("getComputedStyle(document.documentElement).backgroundColor") == "rgb(245, 235, 215)",
                     "Changing the paper did not recolor the live DOM")
        controller.setSetting("theme", "dark")
        assert dom("getComputedStyle(document.documentElement).backgroundColor") == "rgb(245, 235, 215)"
        controller.bookmark()
        assert controller.reading["bookmarked"]
        screenshot("reader-sepia")

        if args.model:
            controller.importModel(QUrl.fromLocalFile(str(args.model.resolve())))
            until(lambda: controller.audio["available"], lambda: f"Kokoro import did not finish: {messages}, {controller.audio}, {controller.playback.pending}", timeout=14)
            click(window.findChild(QObject, "playButton"))
            until(lambda: controller.audio["status"] == "Playing", f"No playback: {messages}", timeout=23)
            until(lambda: controller.audio["position"] > 0, "The media clock did not advance.")
            source = controller.playback.player.source()
            controller.setSetting("speed", 1.25)
            assert controller.playback.player.source() == source
            assert controller.playback.player.playbackRate() == 1.25
            dom("(document.body.dispatchEvent(new WheelEvent('wheel', {bubbles: true})), true)")
            until(lambda: not controller.reading["following"], "Manual scrolling did not suspend follow.")
            controller.followNarration()
            assert controller.reading["following"]
            assert until(lambda: dom("document.querySelector('.spoken')?.dataset.s || ''") == "0", "The first passage was not highlighted.")
            until(lambda: controller.reading["sentence"] == 1, f"Playback did not advance to sentence two: {messages}", timeout=18)
            assert until(lambda: dom("document.querySelector('.spoken')?.dataset.s || ''") == "1", "The second passage was not highlighted.")
            until(lambda: controller.audio["status"] == "Playing" and controller.playback.player.source() != source,
                  "The second sentence never left Buffering.")
            controller.togglePlayback()
            assert controller.audio["status"] == "Paused"
            assert not controller.audio["playing"]
            screenshot("reader-narration")
            assert controller.playback.cache.stats()[0] >= 2
            controller.seek(250)
            until(lambda: controller.playback.pending is None, "Prefetch did not settle.")
            book_id = controller.currentBook["id"]
            controller.removeModel()
            assert not controller.audio["available"]
            controller.openBook(book_id)
            assert controller.playback.resume_ms == 250
            click(window.findChild(QObject, "playButton"))
            until(lambda: controller.audio["status"] == "Playing", "Cached playback did not work without the model.")
            controller.togglePlayback()

        markdown = home / "Harbor.md"
        markdown.write_text("# Coast\n\nThere was an old clock.\n\n## Harbor\n\nSee the **blue lantern** here.\n", encoding="utf-16")
        controller.importFiles([QUrl.fromLocalFile(str(markdown))])
        until(lambda: controller.currentBook.get("title") == "Harbor", "Markdown did not open")
        imported_id = controller.currentBook["id"]
        QTest.keyClick(window, Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier)
        until(lambda: control("findInBookDialog").property("visible"), "Ctrl+F did not open Find in Book")
        control("findBookQuery").setProperty("text", "BLUE LANTERN")
        click(control("submitFindBook"))
        results = control("findBookResults")
        screenshot("find-dialog")
        click(until(lambda: results.property("currentItem"), "No search result was rendered"))
        until(lambda: controller.reading["chapter"] == 1 and reader.property("ready"), "Search did not open the second chapter")
        until(lambda: "blue lantern" in dom("[...document.querySelectorAll('.found')].map(node => node.textContent).join('')"),
              "Search did not mark the matching passage")
        screenshot("find-in-book")

        click(control("leaveReader"))
        first_card = control(f"bookCard{imported_id}")
        second_card = control(f"bookCard{pasted_id}")
        until(lambda: first_card.mapToScene(QPointF()).x() != second_card.mapToScene(QPointF()).x(),
              lambda: f"Books did not fill separate columns in a shelf of width {first_card.parentItem().parentItem().width()}")
        two_book_width = first_card.width()
        assert 120 <= two_book_width <= 252, "Book cards should fit one column"
        assert abs(two_book_width - second_card.width()) < 1
        click(control("newCollection"))
        control("collectionName").setProperty("text", "Reference")
        click(control("saveCollection"))
        assert controller.collections == ["Reference"]
        until(lambda: control("collectionFilter").property("count") == 2, "Empty collection is missing from filters")

        def open_delete(book_id):
            actions = control(f"bookActions{book_id}")
            click(actions)
            menu = actions.property("actionMenu")
            until(lambda: menu.property("visible"), "Book actions did not open")
            name = f"deleteBookAction{book_id}"
            action = until(lambda: menu.findChild(QObject, name) or find_item(menu.property("contentItem"), name),
                           "Missing Delete book action")
            click(action)
            until(lambda: control("deleteBookDialog").property("visible"), "Delete confirmation did not open")

        open_delete(imported_id)
        screenshot("delete-confirmation")
        click(control("cancelDeleteBook"))
        assert imported_id in [book["id"] for book in controller.books]
        open_delete(imported_id)
        click(control("confirmDeleteBook"))
        assert imported_id not in [book["id"] for book in controller.books]
        assert markdown.is_file(), "Deleting a book removed its original file"
        card = control(f"bookCard{pasted_id}")
        until(lambda: abs(card.width() - two_book_width) < 1,
              lambda: f"Book width changed from {two_book_width} to {card.width()} when only one remained")
        cover = find_item(card, "bookCover")
        progress = find_item(card, "bookProgress")
        assert cover is not None and progress is not None
        until(lambda: cover.width() > 0 and progress.width() > 0, "Book card contents did not lay out")
        cover_origin = cover.mapToItem(card, QPointF())
        assert abs(cover_origin.x() - cover_origin.y()) < 1, f"Cover top and side insets differ: {cover_origin}"
        assert abs(card.width() - cover.width() - 2 * cover_origin.x()) < 1, "Cover side insets differ"
        progress_end = progress.mapToItem(card, QPointF(0, progress.height())).y()
        assert card.height() - progress_end >= 17, "The reading progress bar is too close to the card edge"
        screenshot("library-single-book")
        open_delete(pasted_id)
        click(control("confirmDeleteBook"))
        assert not controller.books
        assert not controller.library.bookmarks(pasted_id)
        until(lambda: not controller.playback.deleted_books, "Book audio cleanup did not finish")
        assert not controller.playback.cache.stats()[0], "Deleted book audio remained in cache"

        window.setProperty("screen", "Voice Studio")
        screenshot("voice-studio")
        window.setProperty("screen", "Settings")
        panel = until(lambda: window.findChild(QObject, "settingsPanel"), "Settings panel missing")
        assert panel.property("width") >= 440, f"Settings editor is clipped: {panel.property('width')}"
        category = until(lambda: find_item(window.contentItem(), "settingsCategory0"), "Appearance control missing")
        selected_text_color = category.property("contentItem").property("color").name()
        screenshot("settings")
        assert selected_text_color == "#f2d5dc", f"Dark selected navigation foreground: {selected_text_color}"
    print("Native paste, Find in Book, library deletion, collections, live Sepia, and bookmarks passed."
          + (" Real CPU narration, cache, and sentence advance passed." if args.model else ""))


if __name__ == "__main__":
    run()
