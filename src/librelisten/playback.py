"""Qt playback state and a single narration worker with foreground priority."""

from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from errno import EACCES, ENOSPC, EPERM, EROFS
import logging
from os import utime
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from threading import Event
import wave
from urllib.error import HTTPError, URLError

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

from .remote import RemoteProvider
from .speech import AudioCache, CachedAudio, KokoroCPU, MODELS, SAMPLE, Segment, install_model


LOG = logging.getLogger(__name__)


class Playback(QObject):
    changed = Signal()
    selected = Signal(object)
    finished = Signal()
    error = Signal(str)
    work_done = Signal(object, object, object)
    install_progress = Signal(int)
    book_audio_removed = Signal(str)
    cache_copied = Signal(object)
    remote_permission = Signal(str)
    remote_tested = Signal(str, str, int)

    def __init__(self, model: Path, cache: Path, parent: QObject | None = None):
        super().__init__(parent)
        self.model_root = model.parent
        self.default_model_dir = model
        self.model_kind = "fast"
        self.local_provider = KokoroCPU(model)
        self.remote: RemoteProvider | None = None
        self.grants: dict[tuple[str, str], Event] = {}
        self.cancel_remote = Event()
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

        self.local_voice = "af_heart"
        self.buffer_seconds = 45
        self.limit = 2 * 1024 ** 3
        self.segments: list[Segment] = []
        self.indices = {}
        self.index = -1
        self.epoch = 0
        self.resume_ms = 0
        self.loading_path = None
        self.loading_key = None
        self.loaded_audio: CachedAudio | None = None
        self.timeline: list[tuple[int, int, int]] = []
        self.intent = False
        self.status = "Ready"
        self.pending = None
        self.failed_prefetch = None
        self.deleted_books: dict[str, str] = {}
        self.offline = deque()
        self.download_done = 0
        self.download_total = 0
        self.download_bytes = 0
        self.moving_cache = False
        self.installing = False
        self.install_value = 0
        self.cancel_install = Event()
        self.sleep = QTimer(self, singleShot=True)
        self.sleep.timeout.connect(self.pause)

    @property
    def segment(self) -> Segment | None:
        return self.segments[self.index] if 0 <= self.index < len(self.segments) else None

    @property
    def provider(self):
        return self.remote or self.local_provider

    @property
    def voice(self):
        return self.remote.endpoint.voice if self.remote else self.local_voice

    def select_remote(self, provider: RemoteProvider | None):
        self.stop()
        self.cancel_download()
        self.remote = provider
        self.refresh_timeline()
        self.changed.emit()

    def grant_remote(self, revision: str):
        key = (self.remote.identity, revision)
        self.grants.setdefault(key, Event()).set()
        self.changed.emit()

    def revoke_remote(self, identity: str, revision: str | None = None):
        for key in list(self.grants):
            if key[0] == identity and (revision is None or key[1] == revision):
                self.grants.pop(key).clear()
        if self.remote and identity == self.remote.identity and (
            revision is None or (self.segment and self.segment.revision == revision)
        ):
            self.cancel_remote.set()
            self.cancel_download()
            self.pause()

    def remote_allowed(self, revision: str):
        grant = self.grants.get((self.remote.identity, revision)) if self.remote else None
        return grant is not None and grant.is_set()

    def configure(self, segments: list[Segment], chapter: int, sentence: int, offset_ms: int = 0):
        self.stop()
        self.offline.clear()
        self.download_done = self.download_total = self.download_bytes = 0
        self.segments = segments
        self.indices = {(item.chapter, item.sentence): i for i, item in enumerate(segments)}
        self.index = self.indices.get((chapter, sentence), -1)
        self.resume_ms = offset_ms
        self.refresh_timeline()
        self.changed.emit()

    def choose(self, chapter: int, sentence: int, play: bool = False, offset_ms: int = 0):
        self.stop()
        self.index = self.indices.get((chapter, sentence), -1)
        self.resume_ms = offset_ms
        self.refresh_timeline()
        if play:
            self.play()
        self.changed.emit()

    def set_voice(self, voice: str):
        if voice == self.local_voice:
            return
        if self.remote:
            self.local_voice = voice
            return
        was_playing = self.intent
        self.stop()
        self.local_voice = voice
        self.offline.clear()
        self.download_done = self.download_total = self.download_bytes = 0
        if was_playing:
            self.play()
        self.changed.emit()

    def select_model(self, kind: str) -> bool:
        if kind == self.model_kind:
            return True
        if self.pending is not None:
            self.error.emit("Pause and wait for the current audio task before switching models.")
            return False
        was_playing = self.intent and self.remote is None
        if not self.remote:
            self.stop()
        self.local_provider.close()
        self.model_kind = kind
        bundle = MODELS[kind]
        folder = self.default_model_dir if kind == "fast" else self.model_root / bundle.folder
        self.local_provider = KokoroCPU(folder, bundle)
        if not self.remote:
            self.cancel_download()
        self.refresh_timeline()
        if was_playing and self.local_provider.available():
            self.play()
        self.changed.emit()
        return True

    @property
    def offset(self) -> int:
        return self.resume_ms or int(self.player.position())

    @property
    def word(self):
        if self.loaded_audio is not None:
            return next((cue for cue in self.loaded_audio.words if cue.start_ms <= self.offset < cue.end_ms), None)
        return None

    def refresh_timeline(self):
        """Build a bounded, contiguous window around the current chapter passage."""
        self.timeline = []
        if self.segment is None or self.segment.revision in self.deleted_books:
            return
        chapter = self.segment.chapter
        entries = []
        for index in range(self.index, max(-1, self.index - 65), -1):
            segment = self.segments[index]
            if segment.chapter != chapter:
                break
            audio = self.loaded_audio if index == self.index and self.loaded_audio else self.cache.read(self._key(segment))
            if not audio:
                break
            entries.append((index, audio.duration))
        if not entries:
            return
        entries.reverse()
        for index in range(self.index + 1, min(len(self.segments), self.index + 65)):
            segment = self.segments[index]
            if segment.chapter != chapter:
                break
            audio = self.cache.read(self._key(segment))
            if not audio:
                break
            entries.append((index, audio.duration))
        cursor = 0
        for index, duration in entries:
            self.timeline.append((index, cursor, duration))
            cursor += duration

    def timeline_display(self) -> tuple[int, int, bool]:
        if not self.timeline:
            return 0, 0, False
        first = self.segments[self.timeline[0][0]]
        last_index, last_start, duration = self.timeline[-1]
        full = first.sentence == 0 and (last_index == len(self.segments) - 1
                                      or self.segments[last_index + 1].chapter != first.chapter)
        current = next((start + min(self.offset, length) for index, start, length in self.timeline if index == self.index), 0)
        return current, last_start + duration, full

    def seek_window(self, offset: int):
        if not self.timeline:
            return
        _, length, _ = self.timeline_display()
        target = max(0, min(offset, length - 1))
        for index, start, duration in self.timeline:
            if target < start + duration:
                self._jump_to(index, target - start)
                break

    def stop(self, cancel_remote=True):
        if cancel_remote:
            self.cancel_remote.set()
        self.intent = False
        self.epoch += 1
        self.resume_ms = 0
        self.loading_key = self.loading_path = None
        self.loaded_audio = None
        self.timeline = []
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
        if self.moving_cache:
            self.error.emit("Wait for the audio cache to finish moving.")
            return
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
            self._load(segment, cached)
        elif self.remote and not self.remote_allowed(segment.revision):
            self.intent = False
            self.status = "Paused"
            self.remote_permission.emit("play")
        elif not self.provider.available():
            self.intent = False
            self.status = "Error"
            self.error.emit("Install Kokoro in Voice Studio before playing this passage.")
        elif self.pending is None:
            self._generate(segment, "foreground")
        self.changed.emit()

    def _load(self, segment: Segment, audio: CachedAudio):
        self.loading_path = audio.path
        self.loading_key = self._key(segment)
        self.loaded_audio = audio
        try:
            utime(audio.path, None)
        except OSError:
            pass
        self.refresh_timeline()
        url = QUrl.fromLocalFile(str(audio.path))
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
        elif (status == QMediaPlayer.MediaStatus.BufferedMedia and self.intent
              and self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState):
            self.status = "Playing"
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
            self.loaded_audio = None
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
        keep_request = (self.remote and self.pending and self.pending[0] in {"foreground", "prefetch"}
                        and self.pending[-1] == self._key(self.segments[destination]))
        self.stop(cancel_remote=not keep_request)
        self.index = destination
        self.resume_ms = offset
        self.intent = was_playing
        self.selected.emit(self.segment)
        if self.intent:
            self._play_selected(buffering)
        else:
            self.status = "Paused"
            cached = self.cache.read(self._key(self.segment))
            if cached:
                self._load(self.segment, cached)
        self.refresh_timeline()
        self.changed.emit()

    def seek(self, position: int):
        if self.player.isSeekable() and self.loading_path is not None:
            self.resume_ms = 0
            self.player.setPosition(max(0, min(position, max(0, self.player.duration() - 1))))
        elif self.timeline and self.segment is not None:
            cached = self.cache.read(self._key(self.segment))
            if cached:
                self.resume_ms = max(0, min(position, cached.duration - 1))
                self._load(self.segment, cached)

    def skip_ms(self, delta: int):
        if self.segment is None:
            return
        duration = self.loaded_audio.duration if self.loaded_audio else self.player.duration()
        if duration <= 0:
            duration = next((size for index, _, size in self.timeline if index == self.index), 0)
        if duration <= 0:
            if delta:
                self.jump(1 if delta > 0 else -1)
            return
        offset = self.offset + delta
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
        if self.remote:
            grant = self.grants[(self.remote.identity, segment.revision)]
            cancelled = self.cancel_remote = Event()
            provider = replace(self.remote, permitted=lambda: grant.is_set() and not cancelled.is_set())
        self._submit((kind, self.epoch, key), lambda: cache.render(provider, segment, voice))

    def _schedule_next(self):
        if self.pending is not None:
            return
        if self.deleted_books:
            revision, chapters = next(iter(self.deleted_books.items()))
            self._submit(("delete", self.epoch, revision), lambda: self._delete_audio(revision, chapters))
            return
        if self.intent and self.segment is not None:
            current_key = self._key(self.segment)
            if current_key != self.loading_key:
                self._play_selected(self.status == "Buffering")
                return
            if self.provider.available() and (not self.remote or self.remote_allowed(self.segment.revision)):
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
            cached = self.cache.read(key)
            if cached:
                self.cache.pin(key)
                self.offline.popleft()
                self.download_done += 1
                self.download_bytes += cached.path.stat().st_size
                continue
            if self.remote and not self.remote_allowed(segment.revision):
                self.cancel_download()
            elif self.provider.available():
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
        if kind == "move":
            self.moving_cache = False
            if error is None:
                self.cache_copied.emit(result)
            else:
                LOG.warning("Audio cache move failed (%s)", type(error).__name__)
                self.error.emit(str(error) if isinstance(error, ValueError)
                                else "Could not move the audio cache. The current cache is still active.")
        elif kind == "retire":
            if error is not None:
                LOG.warning("Old cache cleanup failed (%s)", type(error).__name__)
                self.error.emit("The new cache is active. Some old cache files could not be removed.")
        elif kind == "delete":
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
                if isinstance(error, ValueError):
                    detail = str(error)
                elif isinstance(error, HTTPError):
                    detail = f"The model server returned HTTP {error.code}. Retry later or use local model files."
                elif isinstance(error, (TimeoutError, URLError)):
                    detail = "Could not reach the model server. Check your connection or use local model files."
                elif isinstance(error, OSError) and error.errno == ENOSPC:
                    detail = "There is not enough free space to install Kokoro. Free some disk space and retry."
                elif isinstance(error, OSError) and error.errno in {EACCES, EPERM, EROFS}:
                    detail = "LibreListen could not read or write the model files. Check the folder permissions."
                else:
                    detail = "The model could not be installed. Check the files and retry from Voice Studio."
                self.error.emit(detail)
        elif kind == "preview":
            if error is None and not self.intent:
                self.preview.setSource(QUrl.fromLocalFile(str(result[0])))
                self.preview.play()
            elif error is not None:
                self.error.emit("Kokoro could not generate a preview. Check the model files and narration dependencies.")
        elif kind in {"remote-test", "remote-preview"}:
            if error is None:
                if kind == "remote-test":
                    self.remote_tested.emit(key, "", result)
                elif not self.intent:
                    self.preview.setSource(QUrl.fromLocalFile(str(result.path)))
                    self.preview.play()
            elif not isinstance(error, InterruptedError):
                detail = str(error) if isinstance(error, ValueError) else "Could not prepare endpoint audio."
                if kind == "remote-test":
                    self.remote_tested.emit(key, detail, 0)
                self.error.emit(detail)
        elif kind == "offline":
            if error is not None:
                if not isinstance(error, InterruptedError):
                    self.error.emit(str(error) if isinstance(error, ValueError)
                                    else "Could not prepare offline audio. Check the model and cache space.")
                self.cancel_download()
        elif error is not None and epoch == self.epoch and not isinstance(error, InterruptedError):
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
        self.refresh_timeline()
        self.changed.emit()

    def preview_voice(self, voice: str):
        if not self.local_provider.available():
            self.error.emit("Install Kokoro before previewing a voice.")
        elif self.pending is not None:
            self.error.emit("Wait for the current audio or model task to finish.")
        else:
            self.pause()
            self.preview.stop()
            provider, cache = self.local_provider, self.cache
            segment = Segment("voice-preview", 0, 0, SAMPLE)
            self._submit(("preview", self.epoch, ""), lambda: cache.render(provider, segment, voice))
            self.changed.emit()

    def probe_remote(self, provider: RemoteProvider, preview: bool):
        if self.pending is not None:
            self.error.emit("Wait for the current audio or model task to finish.")
            return
        self.pause()
        self.preview.stop()
        cancelled = self.cancel_remote = Event()
        provider = replace(provider, permitted=lambda: not cancelled.is_set())
        voice = provider.endpoint.voice
        segment = Segment("voice-preview", 0, 0, SAMPLE)
        cache = self.cache

        def probe():
            if preview:
                return cache.render(provider, segment, voice)
            with TemporaryDirectory() as directory:
                sample = Path(directory) / "test.wav"
                provider.render(SAMPLE, voice, sample)
                with wave.open(str(sample), "rb") as audio:
                    return audio.getframerate()

        self._submit(("remote-preview" if preview else "remote-test", self.epoch, provider.endpoint.id), probe)
        self.changed.emit()

    def install(self, source: Path | None = None):
        if self.pending is not None:
            self.error.emit("Wait for the current audio or model task to finish.")
            return
        self.installing = True
        self.install_value = 0
        self.cancel_install.clear()
        path, bundle = self.local_provider.directory, self.local_provider.bundle
        self._submit(("install", self.epoch, ""), lambda: install_model(
            path, source, self.cancel_install.is_set, self.install_progress.emit, bundle,
        ))
        self.changed.emit()

    def remove_model(self):
        if self.pending is not None:
            self.error.emit("Wait for the current audio or model task to finish.")
            return
        if not self.remote:
            self.pause()
        self.local_provider.close()
        if self.local_provider.directory.exists():
            shutil.rmtree(self.local_provider.directory)
        self.changed.emit()

    def download(self, chapter: int | None = None):
        entries = [item for item in self.segments if chapter is None or item.chapter == chapter]
        if self.remote and entries and not self.remote_allowed(entries[0].revision) and any(
            self.cache.read(self._key(item)) is None for item in entries
        ):
            self.remote_permission.emit("book" if chapter is None else "chapter")
            return
        self.offline = deque(entries)
        self.download_total = len(self.offline)
        self.download_done = self.download_bytes = 0
        self._schedule_next()

    def cancel_download(self):
        if self.remote and self.pending and self.pending[0] == "offline":
            self.cancel_remote.set()
        self.offline.clear()
        self.download_total = self.download_done = 0
        self.changed.emit()

    def move_cache(self, parent: Path):
        if self.intent or self.pending is not None:
            self.error.emit("Pause narration and wait for active audio tasks before moving the cache.")
            return
        previous_offset = self.offset
        self.stop()
        self.resume_ms = previous_offset
        self.moving_cache = True
        self._submit(("move", self.epoch, ""), lambda: self.cache.relocate(parent))
        self.changed.emit()

    def use_cache(self, destination: Path):
        previous = self.cache
        self.cache = AudioCache(destination)
        self.refresh_timeline()
        self._submit(("retire", self.epoch, ""), previous.retire)

    def _delete_audio(self, revision: str, chapters: str):
        self.cache.remove_revision(revision)
        for model in MODELS.values():
            self.cache.remove_book(revision, chapters, model.identity)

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
                self._delete_audio(revision, chapters)
            except (ValueError, OSError):
                LOG.warning("Book audio cleanup could not finish during shutdown")
            else:
                self.book_audio_removed.emit(revision)
        self.local_provider.close()
