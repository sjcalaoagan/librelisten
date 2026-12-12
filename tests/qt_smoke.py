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
from librelisten.speech import SAMPLE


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
    parser.add_argument("--timed-model", type=Path)
    parser.add_argument("--speech-api", action="store_true", help="Exercise a local compatible speech fixture.")
    parser.add_argument("--updates", action="store_true", help="Exercise update notifications with a loopback fixture.")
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
        assert control("appLogo").property("implicitWidth") > 0, "The app logo did not load"
        primary = control("homePrimaryAction")
        paste_action = control("homePasteText")
        assert primary.property("text") == "Import EPUB" and primary.property("kind") == "primary"
        assert paste_action.property("kind") == "outline"
        files = control("importFilesDialog")
        click(primary)
        until(lambda: files.property("visible"), "The home import action did not open the picker")
        assert QMetaObject.invokeMethod(files, "close")
        until(lambda: not files.property("visible"), "The import picker did not close")
        paste = control("pasteDialog")
        click(paste_action)
        until(lambda: paste.property("visible"), "The home paste action did not open the dialog")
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
        play = control("playButton")
        backend_motion = controller.settings["motion"]
        controller.setSetting("motion", True)
        assert play.property("motionDuration") == 0
        controller.setSetting("motion", backend_motion)
        play.forceActiveFocus()
        QTest.keyClick(window, Qt.Key.Key_F6)
        until(lambda: reader.property("activeFocus"), "F6 did not move focus to the chapter")
        QTest.keyClick(window, Qt.Key.Key_F6)
        until(lambda: play.property("activeFocus"), "F6 did not return focus to playback")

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
            until(lambda: controller.playback.pending is None, "Prefetch did not settle.")
            previous = controller.playback.timeline[0]
            controller.seekWindow(200)
            until(lambda: controller.audio["sentence"] == 0 and controller.audio["position"] == 200, "Paused chapter seek did not load the first sentence.")
            controller.seekWindow(previous[2] + 250)
            until(lambda: controller.audio["sentence"] == 1 and controller.audio["position"] == 250, "Paused chapter seek did not load the second sentence.")
            assert not controller.audio["playing"]

            controller.downloadAudio(False)
            until(lambda: not controller.audio["downloadActive"], "Offline audio did not complete", timeout=24)
            assert controller.audio["downloadDone"] >= 2
            prior_cache = controller.playback.cache.directory
            destination = home / "new-cache"
            destination.mkdir()
            controller.moveCache(QUrl.fromLocalFile(str(destination)))
            until(lambda: controller.playback.pending is None, "Cache move did not complete")
            assert controller.playback.cache.directory.parent == destination
            assert controller.prefs["cachePath"] == str(controller.playback.cache.directory)
            assert not list(prior_cache.glob("*/audio.wav"))
            assert list(controller.playback.cache.directory.glob("*/keep")), "Moving the cache lost offline pins"
            book_id = controller.currentBook["id"]
            controller.removeModel()
            assert not controller.audio["available"]
            controller.openBook(book_id)
            assert controller.playback.resume_ms == 250
            click(window.findChild(QObject, "playButton"))
            until(lambda: controller.audio["status"] == "Playing", "Cached playback did not work without the model.")
            controller.togglePlayback()

        if args.timed_model:
            controller.selectModel("timed")
            assert controller.settings["model"] == "timed"
            controller.importModel(QUrl.fromLocalFile(str(args.timed_model.resolve())))
            until(lambda: controller.audio["available"], lambda: f"Timed Kokoro failed to install: {messages}", timeout=16)
            controller.setSetting("highlight", "combined")
            controller.jumpTo(0, 0)
            controller.playNarration()
            assert controller.audio["status"] == "Generating"
            controller.pauseNarration()
            until(lambda: controller.playback.pending is None, "Paused generation did not finish.", timeout=22)
            assert controller.audio["status"] == "Paused" and not controller.audio["playing"]
            controller.playNarration()
            until(lambda: controller.audio["status"] == "Playing" and controller.audio["nativeWords"],
                  "Timed Kokoro did not return validated word cues", timeout=22)
            controller.pauseNarration()
            cached = controller.playback.loaded_audio
            cue = cached.words[1]
            controller.seek(cue.start_ms + 5)
            until(lambda: dom("CSS.highlights.get('spoken-word') ? [...CSS.highlights.get('spoken-word')][0].toString() : ''") == "shore",
                  "The native cue did not highlight the expected DOM word")
            assert dom("document.querySelector('.spoken').dataset.s") == "0"
            controller.setSetting("highlight", "word")
            until(lambda: dom("document.querySelector('.spoken') === null"), "Word-only mode kept the sentence highlight.")
            screenshot("native-word-timing")
            until(lambda: controller.playback.pending is None, "Timed prefetch did not settle.", timeout=22)
            controller.seekWindow(cached.duration + 100)
            until(lambda: controller.audio["sentence"] == 1 and controller.audio["status"] == "Paused", "Timed playback did not seek across sentences")
            assert not controller.audio["nativeWords"], "An unsupported phoneme mapping should use sentence fallback"
            until(lambda: dom("document.querySelector('.spoken')?.dataset.s || ''") == "1",
                  "Sentence fallback did not highlight the uncertain passage")
            reader.forceActiveFocus()
            QTest.keyClick(window, Qt.Key.Key_Left, Qt.KeyboardModifier.AltModifier)
            until(lambda: controller.audio["sentence"] == 0, "Alt+Left did not select the previous sentence")
            QTest.keyClick(window, Qt.Key.Key_Space)
            until(lambda: controller.audio["status"] == "Playing", "Space did not resume narration")
            controller.pauseNarration()
            dom("(document.querySelector('[data-s=\"2\"]').click(), true)")
            until(lambda: controller.audio["sentence"] == 2 and controller.audio["status"] == "Playing",
                  "Click-to-read did not start the selected passage")
            controller.pauseNarration()
            controller.setSetting("highlight", "sentence")

        markdown = home / "Harbor.md"
        markdown.write_text("# Coast\n\nThere was an old clock.\n\n## Harbor\n\nSee the **blue lantern** here.\n", encoding="utf-16")
        controller.importFiles([QUrl.fromLocalFile(str(markdown))])
        until(lambda: controller.currentBook.get("title") == "Harbor", "Markdown did not open")
        imported_id = controller.currentBook["id"]
        until(lambda: reader.property("ready") and dom("document.title") == "Coast", "New chapter did not load for keyboard search")
        reader.forceActiveFocus()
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
        if args.speech_api:
            from test_remote import profile_form, speech_fixture

            origin, requests = cleanup.enter_context(speech_fixture())
            base = origin + "/auth"
            click(control("addSpeechProfile"))
            control("speechProfileName").setProperty("text", "Fixture endpoint")
            control("speechBaseUrl").setProperty("text", base)
            control("speechModelId").setProperty("text", "fixture-model")
            control("speechVoiceId").setProperty("text", "fixture-voice")
            control("speechApiKey").setProperty("text", "fixture-key")
            click(control("saveSpeechProfile"))
            assert len(controller.speechProfiles) == 1 and not requests
            assert "fixture-key" not in "".join(controller.library.connection.iterdump())
            click(control("testSpeechProfile"))
            until(lambda: controller.speechProfiles[0]["status"] == "verified", lambda: f"Test failed: {messages}")
            assert controller.speechProfiles[0]["sampleRate"] == 24_000
            click(control("previewSpeechProfile"))
            until(lambda: not controller.playback.preview.source().isEmpty(), "Preview did not load sample audio.")
            assert [payload["input"] for _, _, payload in requests] == [SAMPLE, SAMPLE]
            until(lambda: not controller.audio["busy"], "Preview work did not finish.")
            click(control("useSpeechProfile"))
            endpoint = controller.speechProvider
            assert endpoint
            until(lambda: controller.hardware.get("logicalCpus", 0) > 0, "Hardware probe did not report the CPU.")
            screenshot("speech-profile")

            controller.pasteText("Consent fixture", "Only this approved passage may be sent.")
            until(lambda: controller.currentBook.get("title") == "Consent fixture", "Consent fixture did not open.")
            until(lambda: control("chapterWebView").property("ready"), "Consent fixture chapter did not load.")
            consent_book = controller.currentBook["id"]
            click(control("playButton"))
            until(lambda: control("remoteSpeechPermission").property("visible"), "Missing book consent prompt.")
            assert len(requests) == 2
            click(control("denyRemoteSpeech"))
            until(lambda: not control("remoteSpeechPermission").property("visible"), "Denial did not close the prompt.")
            assert len(requests) == 2
            click(control("playButton"))
            screenshot("speech-permission")
            click(control("allowRemoteSpeech"))
            until(lambda: controller.playback.cache.stats()[0] >= 2, lambda: f"Approved audio did not cache: {messages}")
            assert len(requests) == 3 and requests[-1][2]["input"] == "Only this approved passage may be sent."
            controller.revokeRemoteSpeech()
            assert not controller.audio["remoteAllowed"]
            controller.openBook(controller.currentBook["id"])
            until(lambda: control("chapterWebView").property("ready"), "Cached fixture chapter did not reload.")
            click(control("playButton"))
            until(lambda: controller.audio["status"] in {"Playing", "Paused"}, "Cached remote playback failed.")
            assert len(requests) == 3

            controller.pasteText("Other fixture", "This second book still needs individual permission.")
            until(lambda: controller.currentBook.get("title") == "Other fixture", "Second fixture did not open.")
            until(lambda: control("chapterWebView").property("ready"), "Second fixture chapter did not load.")
            controller.playNarration()
            assert len(requests) == 3
            click(control("denyRemoteSpeech"))
            previous = controller.speechProfiles[0]
            assert controller.saveSpeechProfile(endpoint, profile_form(origin + "/v1"), "", False, False)
            assert previous["has_key"] and not controller.speechProfiles[0]["has_key"]
            assert not controller.audio["remoteAllowed"]
            controller.deleteSpeechProfile(endpoint)
            assert controller.speechProvider == "" and not controller.speechProfiles
            assert controller.removeBook(consent_book)
            until(lambda: not controller.playback.deleted_books, "Remote audio cleanup did not finish.")
            assert controller.playback.cache.stats()[0] == 1, "Deleting the book left its remote audio in the cache."

        window.setProperty("screen", "Settings")
        panel = until(lambda: window.findChild(QObject, "settingsPanel"), "Settings panel missing")
        assert panel.property("width") >= 440, f"Settings editor is clipped: {panel.property('width')}"
        category = until(lambda: find_item(window.contentItem(), "settingsCategory0"), "Appearance control missing")
        selected_text_color = category.property("contentItem").property("color").name()
        screenshot("settings")
        assert selected_text_color == "#f2d5dc", f"Dark selected navigation foreground: {selected_text_color}"
        if args.updates:
            from unittest.mock import patch
            from test_updates import release_data, release_fixture

            origin, requests, replies = cleanup.enter_context(release_fixture())
            cleanup.enter_context(patch("librelisten.updates.RELEASE_API", origin))
            backend_updates = controller.release_updates
            backend_updates.setSessionToken("")
            replies.extend([(404, b"", {}), (200, release_data("v9.0.1"), {}),
                            (200, release_data("v9.0.1"), {})])
            click(control("settingsCategory8"))
            assert not find_item(window.contentItem(), "openGitHubToken")
            click(control("checkForUpdates"))
            until(lambda: backend_updates.state["result"] == "unavailable", "Missing feedback for an unavailable release")
            click(control("checkForUpdates"))
            notice = control("releaseNotice")
            until(lambda: notice.property("visible"), "A newer release did not show the update banner")
            assert "9.0.1" in backend_updates.state["releaseUrl"]
            assert requests[-1][1] is None
            screenshot("update-notification")
            click(control("dismissReleaseNotice"))
            assert not notice.property("visible")
            click(control("checkForUpdates"))
            until(lambda: not backend_updates.state["checking"], "Second update check did not finish")
            assert not notice.property("visible") and backend_updates.state["available"] == "9.0.1"
    print("App logo, Home import and paste, Find in Book, library deletion, collections, live Sepia, and bookmarks passed."
          + (" Real CPU narration, paused chapter seeking, cache relocation, and sentence advance passed." if args.model else "")
          + (" Native word timing and sentence fallback passed." if args.timed_model else "")
          + (" Speech profile editor, endpoint test, preview, consent, offline cache, and hardware detection passed."
             if args.speech_api else "")
          + (" Public GitHub update checks, notifications, and dismissal passed." if args.updates else ""))


if __name__ == "__main__":
    run()
