"""Connect QML to the local library, reader state, and narration services."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace
import logging
from pathlib import Path
import sqlite3
from uuid import uuid4

from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot

from .documents import find_passages, plain_book, read_book
from .hardware import detect_hardware
from .library import Library
from .playback import Playback
from .remote import CredentialStore, Endpoint, RemoteProvider, SpeechError
from .speech import MODELS, Segment, VOICES
from .updates import ReleaseUpdates


LOG = logging.getLogger(__name__)
DEFAULTS = {
    "theme": "light", "paper": "match", "font": "serif", "size": 20, "width": 680, "leading": 1.85,
    "weight": 400, "spacing": 0, "highlight": "sentence", "highlightColor": "rose", "follow": True,
    "contrast": False, "motion": False, "speed": 1.0, "volume": 80, "buffer": 45, "cacheLimit": 2,
    "voice": "af_heart", "model": "fast", "cachePath": "", "onboarded": False,
}
PAPERS = {
    "light": ["#fdfbf8", "#2c2524", "#594d4b", "#915568", "#eddae1", "#dfe8d6", "#ecdfbf"],
    "dark": ["#1e1c1b", "#f4e8e3", "#cbbab4", "#e6afc1", "#483b3e", "#414e3b", "#594826"],
    "sepia": ["#f5ebd7", "#362a25", "#624f42", "#765161", "#e7cfbf", "#d0d7b6", "#e7d5a6"],
}


class Controller(QObject):
    libraryChanged = Signal()
    prefsChanged = Signal()
    chapterChanged = Signal()
    readingChanged = Signal()
    pageRequested = Signal(str)
    positionRequested = Signal(bool)
    audioChanged = Signal()
    narrationSeeked = Signal()
    importingChanged = Signal()
    message = Signal(str)
    imported = Signal(object, object)
    providersChanged = Signal()
    hardwareChanged = Signal()
    hardwareDetected = Signal(object)
    remoteConsentRequested = Signal("QVariantMap")

    def __init__(self, database: Path, data: Path, cache: Path, parent=None):
        super().__init__(parent)
        self.library = Library(database)
        saved = self.library.get_settings()
        self.release_updates = ReleaseUpdates(self.library, saved.get("appUpdates", {}), self)
        self.prefs = DEFAULTS | {key: saved[key] for key in DEFAULTS.keys() & saved.keys()}
        self.profiles = {item["id"]: Endpoint(**item) for item in saved.get("speechProfiles", [])}
        self.active_profile = saved.get("speechProvider", "")
        self.credentials = CredentialStore()
        self.connection_status = {}
        self.hardware_status = {}
        self.hardware_pending = False
        self.hardwareDetected.connect(self._hardware_detected)
        self.book = None
        self.chapters = []
        self.chapter_index = 0
        self.sentence = 0
        self.epoch = 0
        self.following = self.prefs["follow"]
        self.mode = "read"
        self.importing = False
        self.import_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="document-import")
        self.imported.connect(self._import_finished)
        saved_cache = self.prefs["cachePath"]
        audio_cache = Path(saved_cache) if saved_cache and Path(saved_cache).is_dir() else cache / "audio"
        self.playback = Playback(data / "models" / "kokoro-v1.0-int8", audio_cache, self)
        self.playback.cache_copied.connect(self._cache_copied)
        self.playback.changed.connect(self.audioChanged)
        self.playback.error.connect(self.message)
        self.playback.selected.connect(self._on_audio_selection)
        self.playback.finished.connect(self._finished_book)
        self.playback.book_audio_removed.connect(self._complete_audio_deletion)
        self.playback.remote_permission.connect(self._request_remote_consent)
        self.playback.remote_tested.connect(self._connection_tested)
        self.playback.select_model(self.prefs["model"] if self.prefs["model"] in MODELS else "fast")
        for key in ("voice", "speed", "volume", "buffer", "cacheLimit"):
            self._apply_setting(key, self.prefs[key])
        if self.active_profile in self.profiles:
            self.playback.select_remote(self._remote_provider(self.active_profile))
        else:
            self.active_profile = ""
        for deletion in self.library.pending_audio_deletions():
            self.playback.forget_book(deletion["revision"], deletion["chapters"])

        self.checkpoint = QTimer(self)
        self.checkpoint.setInterval(3000)
        self.checkpoint.timeout.connect(self._save_audio_if_playing)
        self.checkpoint.start()

    @Property("QVariantList", notify=libraryChanged)
    def books(self):
        return self.library.entries()

    @Property("QVariantList", notify=libraryChanged)
    def collections(self):
        return self.library.collections()

    @Property("QVariantMap", notify=prefsChanged)
    def settings(self):
        return self.prefs.copy()

    @Property(QObject, constant=True)
    def updates(self):
        return self.release_updates

    @Property("QVariantMap", notify=prefsChanged)
    def readerStyle(self):
        kind = self.prefs["theme"] if self.prefs["paper"] == "match" else self.prefs["paper"]
        colors = PAPERS[kind]
        font = {"serif": "Georgia, 'Noto Serif', serif", "sans": "system-ui, sans-serif",
                "wide": "Verdana, system-ui, sans-serif"}[self.prefs["font"]]
        mark = colors[3]
        if self.prefs["contrast"]:
            mark = "#f2d5dc" if kind == "dark" else "#55333f"
        highlight = {"rose": 4, "sage": 5, "amber": 6}[self.prefs["highlightColor"]]
        return {"paper": colors[0], "ink": colors[1], "muted": colors[2], "mark": mark,
                "highlight": colors[highlight], "font": font, "size": f'{self.prefs["size"]}px',
                "width": f'{self.prefs["width"]}px', "leading": str(self.prefs["leading"]),
                "weight": str(self.prefs["weight"]), "spacing": f'{self.prefs["spacing"]}em'}

    @Property("QVariantMap", notify=chapterChanged)
    def currentBook(self):
        if not self.book:
            return {}
        return {key: self.book[key] for key in ("id", "title", "author", "cover", "notice")}

    @Property("QVariantList", notify=chapterChanged)
    def chapterList(self):
        return [item.title for item in self.chapters]

    @Property("QVariantMap", notify=readingChanged)
    def reading(self):
        if not self.book:
            return {}
        marks = self.library.bookmarks(self.book["id"])
        prior_count = sum(len(chapter.sentences) for chapter in self.chapters[:self.chapter_index])
        total = sum(len(chapter.sentences) for chapter in self.chapters)
        count = len(self.chapters[self.chapter_index].sentences)
        chapter_progress = round(100 * self.sentence / max(1, count))
        return {"chapter": self.chapter_index, "sentence": self.sentence, "mode": self.mode,
                "following": self.following, "bookmarks": marks, "chapterProgress": chapter_progress,
                "bookmarked": {"chapter": self.chapter_index, "sentence": self.sentence} in marks,
                "progress": 100 if self.book["finished"] else min(99, round(100 * (prior_count + self.sentence) / max(1, total)))}

    @Property(QUrl, notify=chapterChanged)
    def chapterUrl(self):
        return QUrl(f"librelisten://reader/chapter/{self.epoch}") if self.book else QUrl()

    @Property("QVariantList", constant=True)
    def voices(self):
        return [{"id": key, "name": voice[0], "language": voice[1]} for key, voice in VOICES.items()]

    @Property("QVariantList", notify=providersChanged)
    def speechProfiles(self):
        return [profile.public() | self.connection_status.get(profile.id, {"status": "", "sampleRate": 0}) | {
            "needs_key": bool(profile.credential and not profile.vault and profile.credential not in self.credentials.session),
        } for profile in self.profiles.values()]

    @Property(str, notify=providersChanged)
    def speechProvider(self):
        return self.active_profile

    @Property("QVariantMap", notify=hardwareChanged)
    def hardware(self):
        return self.hardware_status | {"pending": self.hardware_pending}

    @Property("QVariantMap", notify=audioChanged)
    def audio(self):
        media = self.playback
        segment = media.segment
        position, duration, full_chapter = media.timeline_display()
        active_word = media.word
        timing_words = bool(media.loaded_audio and media.loaded_audio.words)
        return {
            "status": media.status, "playing": media.intent, "position": int(media.player.position()),
            "chapter": segment.chapter if segment else self.chapter_index,
            "sentence": segment.sentence if segment else self.sentence,
            "duration": int(media.player.duration()), "seekable": media.player.isSeekable(),
            "windowPosition": position, "windowDuration": duration, "fullChapter": full_chapter,
            "nativeWords": timing_words, "word": [active_word.start, active_word.end] if active_word else [],
            "wordSource": segment.text if timing_words and segment else "",
            "modelSize": media.local_provider.bundle.size_mib, "busy": media.pending is not None,
            "cachePath": str(media.cache.directory), "movingCache": media.moving_cache,
            "downloadSize": f"{media.download_bytes / (1024 ** 2):.1f} MiB",
            "available": media.local_provider.available(), "installing": media.installing,
            "modelPresent": media.local_provider.directory.exists(), "installValue": media.install_value,
            "remoteName": media.remote.endpoint.name if media.remote else "",
            "remoteVoice": media.remote.endpoint.voice if media.remote else "",
            "remoteAllowed": bool(self.book and media.remote_allowed(self.book["revision"])),
            "downloadDone": media.download_done, "downloadTotal": media.download_total,
            "downloadActive": bool(media.offline), "sleep": media.sleep.isActive(),
        }

    @Property(bool, notify=importingChanged)
    def importingDocument(self):
        return self.importing

    def _apply_setting(self, name, value):
        if name == "speed":
            self.playback.player.setPlaybackRate(value)
        elif name == "volume":
            self.playback.output.setVolume(value / 100)
            self.playback.preview_output.setVolume(value / 100)
        elif name == "voice":
            self.playback.set_voice(value)
        elif name == "buffer":
            self.playback.buffer_seconds = value
        elif name == "cacheLimit":
            self.playback.limit = value * 1024 ** 3

    @Slot(str, "QVariant")
    def setSetting(self, name: str, value):
        choices = {
            "theme": ("light", "dark"), "paper": ("match", "light", "dark", "sepia"),
            "font": ("serif", "sans", "wide"), "highlight": ("sentence", "paragraph", "word", "combined", "off"),
            "highlightColor": ("rose", "sage", "amber"), "voice": tuple(VOICES),
            "speed": (.75, 1, 1.25, 1.5, 2), "cacheLimit": (1, 2, 5, 10),
        }
        numbers = {"size": (14, 34), "width": (420, 860), "leading": (1.3, 2.2),
                   "spacing": (0, .12), "weight": (400, 600), "volume": (0, 100), "buffer": (15, 120)}
        if name not in DEFAULTS or name in {"model", "cachePath"}:
            return
        if name in choices and value not in choices[name]:
            return
        if name in numbers:
            low, high = numbers[name]
            if not isinstance(value, (float, int)) or not low <= value <= high:
                return
        if isinstance(DEFAULTS[name], bool) and not isinstance(value, bool):
            return
        if self.prefs[name] == value:
            return
        self.prefs[name] = value
        self.library.set_setting(name, value)
        self._apply_setting(name, value)
        self.prefsChanged.emit()
        if name == "follow":
            self.following = value
            self.readingChanged.emit()
            self.positionRequested.emit(value)
        elif name == "highlight":
            self.positionRequested.emit(False)

    @Slot(str)
    def selectModel(self, kind: str):
        if kind not in MODELS or kind == self.playback.model_kind:
            return
        self._save_audio()
        if self.playback.select_model(kind):
            self.library.set_setting("model", kind)
            self.prefs["model"] = kind
            if self.book and self.playback.segment and not self.playback.remote:
                segment = self.playback.segment
                self.library.audio_progress(self.book["id"], segment.chapter, segment.sentence, 0)
            self.prefsChanged.emit()

    def _remote_provider(self, identity):
        return RemoteProvider(self.profiles[identity], self.credentials)

    def _save_profiles(self, profiles, active):
        # Save both records together to keep selection consistent across a restart.
        self.library.set_settings({"speechProfiles": [asdict(profile) for profile in profiles.values()],
                                   "speechProvider": active})
        self.profiles = profiles
        self.active_profile = active

    @Slot(str, "QVariantMap", str, bool, bool, result=bool)
    def saveSpeechProfile(self, identity, values, secret, use_vault, clear_key):
        if self.playback.pending is not None or (identity and identity not in self.profiles):
            return False
        previous = self.profiles.get(identity)
        secret = secret.strip()
        created = ""
        try:
            profile = Endpoint.from_form(identity or uuid4().hex, values)
            preserve_key = previous and previous.base == profile.base and not clear_key and not secret
            if secret and (len(secret) > 4096 or any(not 32 < ord(char) < 127 for char in secret)):
                raise SpeechError("Use an API key containing only printable ASCII characters without spaces.")
            profile.check_transport(bool(secret or (preserve_key and previous.credential)))
            if preserve_key:
                profile = replace(profile, credential=previous.credential, vault=previous.vault)
            elif secret:
                created = uuid4().hex
                stored = self.credentials.remember(created, secret, use_vault)
                profile = replace(profile, credential=created, vault=stored)
            self._save_profiles(self.profiles | {profile.id: profile}, self.active_profile)
        except (SpeechError, sqlite3.Error) as exc:
            if created:
                self.credentials.forget(profile)
            self.message.emit(str(exc) if isinstance(exc, SpeechError) else "Could not save the speech profile.")
            return False
        if previous:
            if previous.credential != profile.credential:
                self.credentials.forget(previous)
            if previous != profile:
                self.playback.revoke_remote(previous.identity)
                self.connection_status.pop(profile.id, None)
        if self.active_profile == profile.id and previous != profile:
            self._activate_speech_provider(profile.id, reset_offset=previous.identity != profile.identity)
        self.providersChanged.emit()
        if secret and use_vault and not profile.vault:
            self.message.emit("The system vault is unavailable. The API key will last for this session.")
        return True

    def _activate_speech_provider(self, identity, reset_offset=True):
        segment = self.playback.segment
        offset = self.playback.offset
        if self.book and segment:
            self.library.audio_progress(self.book["id"], segment.chapter, segment.sentence, 0 if reset_offset else offset)
        self.playback.select_remote(self._remote_provider(identity) if identity else None)
        if not reset_offset:
            self.playback.resume_ms = offset

    @Slot(str)
    def selectSpeechProvider(self, identity):
        if self.playback.pending is not None or identity == self.active_profile or (identity and identity not in self.profiles):
            return
        self._save_profiles(self.profiles, identity)
        self._activate_speech_provider(identity)
        self.providersChanged.emit()

    @Slot(str)
    def deleteSpeechProfile(self, identity):
        profile = self.profiles.get(identity)
        if not profile or self.playback.pending is not None:
            return
        remaining = {key: value for key, value in self.profiles.items() if key != identity}
        was_active = self.active_profile == identity
        self._save_profiles(remaining, "" if was_active else self.active_profile)
        self.playback.revoke_remote(profile.identity)
        self.credentials.forget(profile)
        self.connection_status.pop(identity, None)
        if was_active:
            self._activate_speech_provider("")
        self.providersChanged.emit()

    @Slot(str, bool)
    def testSpeechProfile(self, identity, preview):
        if identity in self.profiles and self.playback.pending is None:
            self.playback.probe_remote(self._remote_provider(identity), preview)

    def _connection_tested(self, identity, error, sample_rate):
        if identity in self.profiles:
            self.connection_status[identity] = {"status": error or "verified", "sampleRate": sample_rate}
            self.providersChanged.emit()

    def _request_remote_consent(self, action):
        if self.book and self.playback.remote:
            profile = self.playback.remote.endpoint
            self.remoteConsentRequested.emit({"revision": self.book["revision"], "identity": profile.identity,
                                              "title": self.book["title"], "name": profile.name,
                                              "base": profile.base, "action": action})

    @Slot("QVariantMap")
    def allowRemoteSpeech(self, request):
        profile = self.playback.remote
        if (not self.book or not profile or self.book["revision"] != request.get("revision")
                or profile.identity != request.get("identity")):
            return
        action = request.get("action")
        if action not in {"play", "chapter", "book"}:
            return
        self.playback.grant_remote(self.book["revision"])
        if action == "play":
            self.playNarration()
        else:
            self.downloadAudio(action == "book")

    @Slot()
    def revokeRemoteSpeech(self):
        if self.book and self.playback.remote:
            self.playback.revoke_remote(self.playback.remote.identity, self.book["revision"])

    @Slot()
    def detectHardware(self):
        if self.hardware_pending:
            return
        self.hardware_pending = True
        self.hardwareChanged.emit()
        future = self.import_worker.submit(detect_hardware)
        future.add_done_callback(lambda result: self.hardwareDetected.emit(result.result() if not result.exception() else {}))

    @Slot(object)
    def _hardware_detected(self, result):
        self.hardware_status = result
        self.hardware_pending = False
        self.hardwareChanged.emit()

    @Slot(str, str)
    def pasteText(self, title: str, text: str):
        self._import(lambda: [plain_book(text, title=title, source_format="Pasted text")])

    @Slot("QVariantList")
    def importFiles(self, urls):
        def load():
            results = []
            for url in urls:
                path = Path(QUrl(url).toLocalFile())
                try:
                    results.append(read_book(path))
                except (OSError, ValueError) as exc:
                    results.append(f"{path.name}: {exc}" if isinstance(exc, ValueError) else f"Could not open {path.name}.")
            return results

        if urls:
            self._import(load)

    def _import(self, callback):
        if self.importing:
            return
        self.importing = True
        self.importingChanged.emit()
        future = self.import_worker.submit(callback)

        def completed(result):
            try:
                contents = result.result()
            except Exception as exc:
                self.imported.emit([], exc)
            else:
                self.imported.emit(contents, None)

        future.add_done_callback(completed)

    def _import_finished(self, contents, error):
        self.importing = False
        self.importingChanged.emit()
        if error:
            LOG.info("Document import ended with %s", type(error).__name__)
            self.message.emit(str(error) if isinstance(error, ValueError) else "The document could not be imported.")
            return
        added = []
        problems = []
        for item in contents:
            if isinstance(item, str):
                problems.append(item)
            else:
                try:
                    added.append(self.library.add(item))
                except sqlite3.Error:
                    LOG.warning("Could not persist imported document")
                    problems.append("Could not save a book to the library. Check free storage.")
        self.libraryChanged.emit()
        if len(added) == 1:
            self.openBook(added[0])
        elif added:
            self.pageRequested.emit("Library")
        if problems:
            self.message.emit("\n".join(problems))

    @Slot(int)
    def openBook(self, book_id: int):
        self._save_audio()
        try:
            self.book, self.chapters = self.library.open(book_id)
        except (ValueError, IndexError) as exc:
            self.message.emit(str(exc))
            return
        self.chapter_index = min(max(self.book["chapter"], 0), len(self.chapters) - 1)
        sentences = self.chapters[self.chapter_index].sentences
        self.sentence = min(max(self.book["sentence"], 0), max(0, len(sentences) - 1))
        self.mode = "read"
        self.following = self.prefs["follow"]
        segments = [
            Segment(self.book["revision"], chapter, sentence, text)
            for chapter, content in enumerate(self.chapters)
            for sentence, text in enumerate(content.sentences)
        ]
        target = self.chapter_index, self.sentence
        audio_target = self.book["audio_chapter"], self.book["audio_sentence"]
        offset = self.book["audio_ms"]
        if offset > 0 and any((segment.chapter, segment.sentence) == audio_target for segment in segments):
            if audio_target != target:
                self.following = False
            target = audio_target
        else:
            offset = 0
        self.playback.configure(segments, *target, offset)
        self._reload()
        self.pageRequested.emit("Reader")
        self.libraryChanged.emit()
        if self.book["notice"]:
            self.message.emit(self.book["notice"])

    def _reload(self):
        self.epoch += 1
        self.chapterChanged.emit()
        self.readingChanged.emit()

    @Slot()
    def leaveReader(self):
        self._save_audio()
        self.playback.pause()
        self.libraryChanged.emit()

    @Slot(int, str, str, str)
    def editBook(self, book_id: int, title: str, author: str, collections: str):
        try:
            self.library.edit(book_id, title, author, collections.split(","))
        except ValueError as exc:
            self.message.emit(str(exc))
            return
        self.libraryChanged.emit()

    @Slot(str, result=bool)
    def createCollection(self, name: str):
        try:
            self.library.create_collection(name)
        except ValueError as exc:
            self.message.emit(str(exc))
            return False
        except sqlite3.Error:
            LOG.warning("Could not create a collection")
            self.message.emit("The collection could not be saved. Try again in a moment.")
            return False
        self.libraryChanged.emit()
        return True

    @Slot(int, result=bool)
    def removeBook(self, book_id: int):
        try:
            removed = self.library.delete(book_id)
        except sqlite3.Error:
            LOG.warning("Could not delete book from the library")
            self.message.emit("The book could not be deleted. Try again in a moment.")
            return False
        if removed is None:
            self.message.emit("This book is already out of your library.")
            self.libraryChanged.emit()
            return True
        if self.book and self.book["id"] == book_id:
            self.playback.configure([], 0, 0)
            self.book = None
            self.chapters = []
            self._reload()
            self.pageRequested.emit("Library")
        self.playback.forget_book(removed["revision"], removed["chapters"])
        self.libraryChanged.emit()
        self.message.emit("Book deleted from your library.")
        return True

    @Slot(str)
    def _complete_audio_deletion(self, revision: str):
        try:
            self.library.finish_audio_deletion(revision)
        except sqlite3.Error:
            LOG.warning("Could not mark the book audio cleanup complete")

    @Slot(str, result="QVariantMap")
    def findInBook(self, query: str):
        return find_passages(self.chapters, query)

    @Slot(int, int)
    def jumpTo(self, chapter: int, sentence: int):
        if not 0 <= chapter < len(self.chapters):
            return
        self._save_audio()
        was_playing = self.playback.intent
        self.following = self.prefs["follow"]
        previous = self.chapter_index
        self.chapter_index = chapter
        self.sentence = max(0, min(sentence, len(self.chapters[chapter].sentences) - 1))
        self.playback.choose(chapter, self.sentence, was_playing)
        self.library.progress(self.book["id"], chapter, self.sentence)
        if previous != chapter:
            self._reload()
        else:
            self.readingChanged.emit()
            self.positionRequested.emit(True)

    @Slot(str)
    def setReaderMode(self, mode: str):
        if mode in {"read", "listen", "focus"}:
            self.mode = mode
            self.readingChanged.emit()

    @Slot(int, int)
    def passage(self, epoch: int, sentence: int):
        if self._valid_anchor(epoch, sentence):
            self.jumpTo(self.chapter_index, sentence)
            if not self.playback.intent:
                self.playback.play()

    def _valid_anchor(self, epoch, sentence):
        return self.book and epoch == self.epoch and 0 <= sentence < len(self.chapters[self.chapter_index].sentences)

    @Slot(int)
    def manualScroll(self, epoch: int):
        if epoch == self.epoch and self.following:
            self.following = False
            self.readingChanged.emit()

    @Slot(int, int)
    def readPosition(self, epoch: int, sentence: int):
        if self._valid_anchor(epoch, sentence) and not self.following and self.sentence != sentence:
            self.sentence = sentence
            self.library.progress(self.book["id"], self.chapter_index, sentence)
            self.readingChanged.emit()

    @Slot()
    def followNarration(self):
        self.following = True
        segment = self.playback.segment
        if segment:
            previous = self.chapter_index
            self.chapter_index, self.sentence = segment.chapter, segment.sentence
            self.library.progress(self.book["id"], segment.chapter, segment.sentence)
            if previous != self.chapter_index:
                self._reload()
                return
        self.readingChanged.emit()
        self.positionRequested.emit(True)

    @Slot()
    def bookmark(self):
        if self.book:
            self.library.toggle_bookmark(self.book["id"], self.chapter_index, self.sentence)
            self.readingChanged.emit()

    @Slot()
    def playNarration(self):
        if self.book and not self.playback.intent:
            segment = self.playback.segment
            if not segment or (not self.playback.loading_path and not self.playback.resume_ms
                               and self.playback.status == "Ready"
                               and (segment.chapter, segment.sentence) != (self.chapter_index, self.sentence)):
                self.playback.choose(self.chapter_index, self.sentence)
            self.playback.play()
            self.positionRequested.emit(False)

    @Slot()
    def pauseNarration(self):
        if self.playback.intent:
            self._save_audio()
            self.playback.pause()

    @Slot()
    def stopNarration(self):
        if self.book:
            self._save_audio()
            self.playback.stop()
            self.playback.refresh_timeline()
            self.audioChanged.emit()

    @Slot()
    def togglePlayback(self):
        if self.playback.intent:
            self.pauseNarration()
        else:
            self.playNarration()

    @Slot(int)
    def skipSentence(self, step: int):
        if self.book:
            self.playback.jump(step)

    @Slot(int)
    def skipSeconds(self, seconds: int):
        self.seekRelative(seconds * 1000)

    @Slot(int)
    def seekRelative(self, milliseconds: int):
        if self.book and milliseconds:
            self.playback.skip_ms(milliseconds)
            self._save_audio()
            self.narrationSeeked.emit()

    @Slot(int)
    def seekWindow(self, value: int):
        self.playback.seek_window(value)
        self._save_audio()
        self.narrationSeeked.emit()

    @Slot(int)
    def seek(self, value: int):
        self.playback.seek(value)
        self._save_audio()
        self.narrationSeeked.emit()

    @Slot(int)
    def sleepTimer(self, minutes: int):
        self.playback.sleep.stop()
        if 0 < minutes <= 120:
            self.playback.sleep.start(minutes * 60_000)
        self.audioChanged.emit()

    @Slot(str)
    def previewVoice(self, voice: str):
        if voice in VOICES:
            self.playback.preview_voice(voice)

    @Slot()
    def installModel(self):
        self.playback.install()

    @Slot(QUrl)
    def importModel(self, folder: QUrl):
        if folder.isLocalFile():
            self.playback.install(Path(folder.toLocalFile()))

    @Slot()
    def cancelInstallation(self):
        self.playback.cancel_install.set()

    @Slot()
    def removeModel(self):
        try:
            self.playback.remove_model()
        except OSError:
            self.message.emit("Could not remove the model files. Check their permissions.")

    @Slot(bool)
    def downloadAudio(self, whole_book: bool):
        self.playback.download(None if whole_book else self.chapter_index)

    @Slot()
    def cancelDownload(self):
        self.playback.cancel_download()

    @Slot()
    def clearCache(self):
        if self.playback.pending is not None:
            self.message.emit("Wait for the current audio task before clearing the cache.")
            return
        self.playback.clean_cache(0)
        self.message.emit("Unused audio cache cleared. Offline downloads were kept.")

    @Slot(QUrl)
    def moveCache(self, folder: QUrl):
        if folder.isLocalFile():
            self._save_audio()
            self.playback.move_cache(Path(folder.toLocalFile()))

    @Slot(object)
    def _cache_copied(self, destination: Path):
        try:
            self.library.set_setting("cachePath", str(destination))
        except sqlite3.Error:
            self.message.emit("The audio was copied, but its location could not be saved. The current cache is still active.")
            return
        self.prefs["cachePath"] = str(destination)
        self.playback.use_cache(destination)
        self.prefsChanged.emit()
        self.message.emit("Audio cache moved.")

    @Slot(result=str)
    def cacheUsage(self):
        count, used = self.playback.cache.stats()
        return f"{used / (1024 ** 2):.1f} MiB · {count} cached segments"

    def _save_audio(self):
        segment = self.playback.segment
        if self.book and segment and self.playback.loading_path is not None:
            offset = self.playback.offset
            self.library.audio_progress(self.book["id"], segment.chapter, segment.sentence, offset)

    def _save_audio_if_playing(self):
        if self.playback.intent:
            self._save_audio()

    def _on_audio_selection(self, segment: Segment):
        previous = self.chapter_index
        self.library.audio_progress(self.book["id"], segment.chapter, segment.sentence, self.playback.resume_ms)
        if not self.following:
            self.positionRequested.emit(False)
            return
        self.chapter_index, self.sentence = segment.chapter, segment.sentence
        self.library.progress(self.book["id"], self.chapter_index, self.sentence)
        if previous != self.chapter_index:
            self._reload()
        else:
            self.readingChanged.emit()
            self.positionRequested.emit(False)

    def _finished_book(self):
        if self.book:
            self.library.finish(self.book["id"])
            self.book["finished"] = 1
            self.readingChanged.emit()
            self.libraryChanged.emit()

    def shutdown(self):
        self.release_updates.close()
        self._save_audio()
        self.import_worker.shutdown(wait=True, cancel_futures=True)
        self.playback.shutdown()
        self.library.connection.close()
