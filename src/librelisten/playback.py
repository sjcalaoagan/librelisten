"""Qt playback state and a single narration worker with foreground priority."""

from collections import deque
from concurrent.futures import ThreadPoolExecutor
import logging
from pathlib import Path
import shutil
from threading import Event

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

from .speech import AudioCache, KokoroCPU, SAMPLE, Segment, install_model


LOG = logging.getLogger(__name__)


class Playback(QObject):
    changed = Signal()
    selected = Signal(object)
    finished = Signal()
    error = Signal(str)
    work_done = Signal(object, object, object)
    install_progress = Signal(int)
    book_audio_removed = Signal(str)

    def __init__(self, model: Path, cache: Path, parent: QObject | None = None):
        super().__init__(parent)
        self.provider = KokoroCPU(model)
        self.cache = AudioCache(cache)
        self.worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="narration")
        self.work_done.connect(self._complete)
        self.install_progress.connect(self._report_install)

        self.player = QMediaPlayer(self)
        self.output = QAudioOutput(self)
        self.player.setAudioOutput(self.output)
        self.player.mediaStatusChanged.connect(self._media_status)
        self.player.playbackStateChanged.connect(self._playback_state)
        self.player.positionChanged.connect(lambda _: self.changed.emit())
        self.player.errorOccurred.connect(self._media_error)

        self.preview = QMediaPlayer(self)
        self.preview_output = QAudioOutput(self)
        self.preview.setAudioOutput(self.preview_output)
        self.preview.mediaStatusChanged.connect(lambda _: self.changed.emit())

        self.voice = "af_heart"
        self.buffer_seconds = 45
        self.limit = 2 * 1024 ** 3
        self.segments: list[Segment] = []
        self.indices = {}
        self.index = -1
        self.epoch = 0
        self.resume_ms = 0
        self.loading_path = None
        self.loading_key = None
        self.intent = False
        self.status = "Ready"
        self.pending = None
        self.failed_prefetch = None
        self.deleted_books: dict[str, str] = {}
        self.offline = deque()
        self.download_done = 0
        self.download_total = 0
        self.installing = False
        self.install_value = 0
        self.cancel_install = Event()
        self.sleep = QTimer(self, singleShot=True)
        self.sleep.timeout.connect(self.pause)

    @property
    def segment(self) -> Segment | None:
        return self.segments[self.index] if 0 <= self.index < len(self.segments) else None

    def configure(self, segments: list[Segment], chapter: int, sentence: int, offset_ms: int = 0):
        self.stop()
        self.offline.clear()
        self.download_done = self.download_total = 0
        self.segments = segments
        self.indices = {(item.chapter, item.sentence): i for i, item in enumerate(segments)}
        self.index = self.indices.get((chapter, sentence), -1)
        self.resume_ms = offset_ms
        self.changed.emit()

    def choose(self, chapter: int, sentence: int, play: bool = False, offset_ms: int = 0):
        self.stop()
        self.index = self.indices.get((chapter, sentence), -1)
        self.resume_ms = offset_ms
        if play:
            self.play()
        self.changed.emit()

    def set_voice(self, voice: str):
        if voice == self.voice:
            return
        was_playing = self.intent
        self.stop()
        self.voice = voice
        self.offline.clear()
        self.download_done = self.download_total = 0
        if was_playing:
            self.play()
        self.changed.emit()

    def stop(self):
        self.intent = False
        self.epoch += 1
        self.resume_ms = 0
        self.loading_key = self.loading_path = None
        self.failed_prefetch = None
        self.player.stop()
        self.player.setSource(QUrl())
        self.preview.stop()
        self.status = "Ready"

    def pause(self):
        self.intent = False
        self.player.pause()
        if self.segment is not None:
            self.status = "Paused"
        self.changed.emit()

    def play(self):
        if self.segment is None:
            self.error.emit("There is no narratable text at this location.")
            return
        self.preview.stop()
        self.intent = True
        if self.loading_path is not None and self.player.mediaStatus() in {
            QMediaPlayer.MediaStatus.LoadedMedia, QMediaPlayer.MediaStatus.BufferedMedia, QMediaPlayer.MediaStatus.EndOfMedia,
        }:
            if self.player.mediaStatus() == QMediaPlayer.MediaStatus.EndOfMedia:
                self.player.setPosition(0)
            self.player.play()
        else:
            self._play_selected()

    def _key(self, segment: Segment):
        return segment.key(self.provider.identity, self.voice)

    def _play_selected(self, buffering: bool = False):
        segment = self.segment
        if segment is None:
            return
        self.status = "Buffering" if buffering else "Generating"
        if segment.revision in self.deleted_books:
            self.changed.emit()
            return
        cached = self.cache.read(self._key(segment))
        if cached:
            self._load(segment, cached[0])
        elif not self.provider.available():
            self.intent = False
            self.status = "Error"
            self.error.emit("Install Kokoro in Voice Studio before playing this passage.")
        elif self.pending is None:
            self._generate(segment, "foreground")
        self.changed.emit()

    def _load(self, segment: Segment, path: Path):
        self.loading_path = path
        self.loading_key = self._key(segment)
        # Distinct sentence keys give each source an independent resume position.
        url = QUrl.fromLocalFile(str(path))
        if self.player.source() != url:
            self.player.setSource(url)
        elif self.player.mediaStatus() in {QMediaPlayer.MediaStatus.LoadedMedia, QMediaPlayer.MediaStatus.BufferedMedia}:
            self._start_loaded()

    def _start_loaded(self):
        if self.resume_ms:
            self.player.setPosition(min(self.resume_ms, max(0, self.player.duration() - 1)))
            self.resume_ms = 0
        if self.intent:
            self.player.play()
        else:
            self.status = "Paused"
        self._schedule_next()
        self.changed.emit()

    def _media_status(self, status):
        if self.loading_path is None:
            return
        if status == QMediaPlayer.MediaStatus.LoadedMedia:
            self._start_loaded()
        elif status == QMediaPlayer.MediaStatus.StalledMedia and self.intent:
            self.status = "Buffering"
        elif status == QMediaPlayer.MediaStatus.EndOfMedia and self.intent:
            if self.index + 1 >= len(self.segments):
                self.pause()
                self.finished.emit()
            else:
                self.jump(1, buffering=True)
        self.changed.emit()

    def _media_error(self, error, description: str):
        if error != QMediaPlayer.Error.NoError and self.loading_path is not None:
            LOG.warning("Qt media error %s", error.name)
            self.intent = False
            self.status = "Error"
            self.loading_path = self.loading_key = None
            self.error.emit(description or "The audio file could not be played.")
            self.changed.emit()

    def _playback_state(self, state):
        if state == QMediaPlayer.PlaybackState.PlayingState and self.intent:
            self.status = "Playing"
            self._schedule_next()
        self.changed.emit()

    def jump(self, change: int, buffering: bool = False):
        if self.segment is None:
            return
        destination = max(0, min(self.index + change, len(self.segments) - 1))
        self._jump_to(destination, 0, buffering)

    def _jump_to(self, destination: int, offset: int, buffering: bool = False):
        if destination == self.index:
            self.seek(offset)
            return
        was_playing = self.intent
        self.stop()
        self.index = destination
        self.resume_ms = offset
        self.selected.emit(self.segment)
        self.intent = was_playing
        if self.intent:
            self._play_selected(buffering)
        self.changed.emit()

    def seek(self, position: int):
        if self.player.isSeekable():
            self.player.setPosition(max(0, min(position, max(0, self.player.duration() - 1))))

    def skip(self, seconds: int):
        if self.segment is None:
            return
        duration = self.player.duration()
        if duration <= 0:
            self.jump(1 if seconds > 0 else -1)
            return
        offset = self.player.position() + seconds * 1000
        destination = self.index
        while offset < 0 and destination > 0:
            destination -= 1
            previous = self.cache.read(self._key(self.segments[destination]))
            if not previous:
                self._jump_to(destination, 0)
                return
            duration = previous[1]
            offset += duration
        while offset >= duration and destination + 1 < len(self.segments):
            destination += 1
            offset -= duration
            following = self.cache.read(self._key(self.segments[destination]))
            if not following:
                self._jump_to(destination, 0)
                return
            duration = following[1]
        self._jump_to(destination, max(0, min(offset, duration - 1)))

    def _submit(self, job, callback):
        self.pending = job
        future = self.worker.submit(callback)

        def notify(result):
            try:
                value = result.result()
            except Exception as exc:
                self.work_done.emit(job, None, exc)
            else:
                self.work_done.emit(job, value, None)

        future.add_done_callback(notify)

    def _generate(self, segment: Segment, kind: str):
        voice = self.voice
        cache, provider = self.cache, self.provider
        key = self._key(segment)
        self._submit((kind, self.epoch, key), lambda: cache.render(provider, segment, voice))

    def _schedule_next(self):
        if self.pending is not None:
            return
        if self.deleted_books:
            revision, chapters = next(iter(self.deleted_books.items()))
            self._submit(("delete", self.epoch, revision), lambda: self.cache.remove_book(
                revision, chapters, self.provider.identity,
            ))
            return
        if self.intent and self.segment is not None:
            current_key = self._key(self.segment)
            if current_key != self.loading_key:
                self._play_selected(self.status == "Buffering")
                return
            if self.provider.available():
                remaining = max(0, self.player.duration() - self.player.position())
                for segment in self.segments[self.index + 1:self.index + 49]:
                    if remaining >= self.buffer_seconds * 1000:
                        break
                    key = self._key(segment)
                    data = self.cache.read(key)
                    if data:
                        remaining += data[1]
                    else:
                        if self.failed_prefetch != key:
                            self._generate(segment, "prefetch")
                            return
                        break
        while self.offline:
            segment = self.offline[0]
            key = self._key(segment)
            if self.cache.read(key):
                self.cache.pin(key)
                self.offline.popleft()
                self.download_done += 1
                continue
            if self.provider.available():
                self._generate(segment, "offline")
            else:
                self.error.emit("Install Kokoro to finish this download.")
                self.cancel_download()
            break
        self.changed.emit()

    def _report_install(self, value: int):
        if self.installing and value != self.install_value:
            self.install_value = value
            self.changed.emit()

    def _complete(self, job, result, error):
        if self.pending != job:
            return
        self.pending = None
        kind, epoch, key = job
        if kind == "delete":
            self.deleted_books.pop(key, None)
            if error is not None:
                LOG.warning("Book audio cleanup failed (%s)", type(error).__name__)
                self.error.emit("Book deleted. Some downloaded audio could not be removed from the cache.")
            else:
                self.book_audio_removed.emit(key)
        elif kind == "install":
            self.installing = False
            if error is not None and not isinstance(error, InterruptedError):
                LOG.warning("Model installation failed (%s)", type(error).__name__)
                self.error.emit(str(error) if isinstance(error, ValueError) else "Download or copy failed. Check the connection, files, and available space.")
        elif kind == "preview":
            if error is None and not self.intent:
                self.preview.setSource(QUrl.fromLocalFile(str(result[0])))
                self.preview.play()
            elif error is not None:
                self.error.emit("Kokoro could not generate a preview. Check the model files and narration dependencies.")
        elif kind == "offline":
            if error is not None:
                self.error.emit("Could not prepare offline audio. Check the model and cache space.")
                self.cancel_download()
        elif error is not None and epoch == self.epoch:
            if kind == "foreground" or (self.segment is not None and key == self._key(self.segment)):
                LOG.warning("Narration failed (%s)", type(error).__name__)
                self.intent = False
                self.status = "Error"
                self.error.emit(str(error) if isinstance(error, ValueError) else "Narration failed. Check Voice Studio and retry.")
            else:
                self.failed_prefetch = key
        self._schedule_next()
        if self.pending is None:
            self.clean_cache(self.limit)
        self.changed.emit()

    def preview_voice(self, voice: str):
        if not self.provider.available():
            self.error.emit("Install Kokoro before previewing a voice.")
        elif self.pending is not None:
            self.error.emit("Wait for the current audio or model task to finish.")
        else:
            self.pause()
            self.preview.stop()
            provider, cache = self.provider, self.cache
            segment = Segment("voice-preview", 0, 0, SAMPLE)
            self._submit(("preview", self.epoch, ""), lambda: cache.render(provider, segment, voice))
            self.changed.emit()

    def install(self, source: Path | None = None):
        if self.pending is not None:
            self.error.emit("Wait for the current audio or model task to finish.")
            return
        self.installing = True
        self.install_value = 0
        self.cancel_install.clear()
        path = self.provider.directory
        self._submit(("install", self.epoch, ""), lambda: install_model(
            path, source, self.cancel_install.is_set, self.install_progress.emit,
        ))
        self.changed.emit()

    def remove_model(self):
        if self.pending is not None:
            self.error.emit("Wait for the current audio or model task to finish.")
            return
        self.pause()
        self.provider.close()
        if self.provider.directory.exists():
            shutil.rmtree(self.provider.directory)
        self.changed.emit()

    def download(self, chapter: int | None = None):
        self.offline = deque(item for item in self.segments if chapter is None or item.chapter == chapter)
        self.download_total = len(self.offline)
        self.download_done = 0
        self._schedule_next()

    def cancel_download(self):
        self.offline.clear()
        self.download_total = self.download_done = 0
        self.changed.emit()

    def forget_book(self, revision: str, chapters: str):
        self.deleted_books[revision] = chapters
        self._schedule_next()

    def clean_cache(self, limit: int):
        if self.pending is not None:
            return
        protected = {self.loading_key} if self.loading_key else set()
        if not self.preview.source().isEmpty():
            protected.add(Path(self.preview.source().toLocalFile()).parent.name)
        # Retain prepared buffer entries for the active voice until the chapter advances.
        if self.intent and self.index >= 0:
            protected.update(self._key(item) for item in self.segments[self.index:self.index + 49])
        try:
            self.cache.trim(limit, protected)
        except OSError:
            LOG.warning("Audio cache cleanup could not complete")

    def shutdown(self):
        self.stop()
        self.cancel_install.set()
        self.pending = None
        self.worker.shutdown(wait=True, cancel_futures=True)
        for revision, chapters in self.deleted_books.items():
            try:
                self.cache.remove_book(revision, chapters, self.provider.identity)
            except (ValueError, OSError):
                LOG.warning("Book audio cleanup could not finish during shutdown")
            else:
                self.book_audio_removed.emit(revision)
        self.provider.close()
