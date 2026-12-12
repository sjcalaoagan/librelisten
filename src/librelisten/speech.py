"""Kokoro CPU model management and content-addressed audio generation."""

from dataclasses import asdict, dataclass
from functools import lru_cache
from hashlib import file_digest, sha256
import importlib.util
import json
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
from typing import NamedTuple, Protocol
from urllib.request import urlopen
import wave

from .alignment import WordCue, map_phonemes, validate_cues


MODEL_RELEASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
MODEL_FILES = {
    "kokoro-v1.0.int8.onnx": "6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb",
    "voices-v1.0.bin": "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
}
MODEL_ID = "kokoro-v1.0-int8-6e742170"

@dataclass(frozen=True)
class ModelBundle:
    identity: str
    folder: str
    release: str
    files: dict[str, str]
    file_sizes: tuple[int, ...]

    @property
    def size_mib(self):
        return round(sum(self.file_sizes) / 1024 ** 2)


MODELS = {
    "fast": ModelBundle(MODEL_ID, "kokoro-v1.0-int8", MODEL_RELEASE, MODEL_FILES, (92_361_271, 28_214_398)),
    "timed": ModelBundle(
        "kokoro-v1.0-int8-native-ae315a79", "kokoro-v1.0-int8-timed",
        "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/",
        MODEL_FILES | {"kokoro-v1.0.int8.onnx": "ae315a79b623f244700e4afb9246c46a26066782e049ba174bf3ba433970ee9c"},
        (114_119_327, 28_214_398),
    ),
}

VOICES = {
    "af_heart": ("Heart", "English (US)", "en-us"),
    "af_bella": ("Bella", "English (US)", "en-us"),
    "bm_george": ("George", "English (UK)", "en-gb"),
}
SAMPLE = "The morning opened slowly, as though the trees were deciding how much of it to let through."


def verified_model(directory: Path, bundle: ModelBundle = MODELS["fast"]) -> bool:
    try:
        for name, expected in bundle.files.items():
            with (directory / name).open("rb") as stream:
                if file_digest(stream, "sha256").hexdigest() != expected:
                    return False
    except OSError:
        return False
    return True


def install_model(directory: Path, source: Path | None = None, cancelled=lambda: False, progress=lambda _: None,
                  bundle: ModelBundle = MODELS["fast"]):
    if verified_model(directory, bundle):
        return
    if directory.exists():
        raise ValueError("Remove the incomplete or modified model before reinstalling it.")
    directory.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="kokoro-", dir=directory.parent) as staging:
        staged = Path(staging) / "model"
        staged.mkdir()
        installed_bytes = 0
        total_bytes = sum(bundle.file_sizes)
        for name, expected_size in zip(bundle.files, bundle.file_sizes, strict=True):
            try:
                input_stream = (source / name).open("rb") if source else urlopen(bundle.release + name, timeout=20)
            except FileNotFoundError:
                if source:
                    raise ValueError(f"The selected folder is missing {name}. Choose the folder with both Kokoro files.") from None
                raise
            with input_stream as stream, (staged / name).open("wb") as output:
                total = 0
                while chunk := stream.read(256 * 1024):
                    if cancelled():
                        raise InterruptedError("Model installation cancelled.")
                    total += len(chunk)
                    if total > expected_size:
                        raise ValueError("The model file was larger than expected.")
                    output.write(chunk)
                    progress(min(99, (installed_bytes + total) * 100 // total_bytes))
                if total != expected_size:
                    raise ValueError("The model file was incomplete.")
            installed_bytes += total
        if not verified_model(staged, bundle):
            raise ValueError("The Kokoro model files did not match the expected checksums.")
        if cancelled():
            raise InterruptedError("Model installation cancelled.")
        staged.rename(directory)
        progress(100)


class Provider(Protocol):
    identity: str

    def available(self) -> bool: ...
    def render(self, text: str, voice: str, output: Path) -> tuple[WordCue, ...] | None: ...
    def close(self) -> None: ...


class KokoroCPU:
    def __init__(self, model_dir: Path, bundle: ModelBundle = MODELS["fast"]):
        self.bundle = bundle
        self.identity = bundle.identity
        self.directory = model_dir
        self.engine = None

    def available(self) -> bool:
        return importlib.util.find_spec("kokoro_onnx") is not None and all(
            (self.directory / name).is_file() for name in self.bundle.files
        )

    def render(self, text: str, voice: str, output: Path):
        if not self.available():
            raise ValueError("Install the CPU narration dependencies and Kokoro model files in Voice Studio.")
        import numpy as np
        import onnxruntime

        if self.engine is None:
            from kokoro_onnx import Kokoro

            if not verified_model(self.directory, self.bundle):
                raise ValueError("The installed Kokoro files did not pass their integrity check.")
            onnxruntime.disable_telemetry_events()
            model, voices = (self.directory / name for name in self.bundle.files)
            options = onnxruntime.SessionOptions()
            options.add_session_config_entry("session.intra_op.allow_spinning", "0")
            options.add_session_config_entry("session.inter_op.allow_spinning", "0")
            session = onnxruntime.InferenceSession(str(model), sess_options=options, providers=["CPUExecutionProvider"])
            self.engine = Kokoro.from_session(session, str(voices))

        language = VOICES[voice][2]
        samples, rate, native = self.engine.create_timed(text, voice=voice, lang=language, speed=1.0)
        if not samples.size or not np.isfinite(samples).all():
            raise ValueError("The narrator returned invalid audio.")
        with wave.open(str(output), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(rate)
            wav.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
        if not native:
            return ()
        from phonemizer import phonemize

        try:
            return map_phonemes(text, native, lambda words: phonemize(
                words, language, preserve_punctuation=True, with_stress=True, strip=True,
            ), round(samples.size * 1000 / rate))
        except (RuntimeError, ValueError):
            return ()

    def close(self):
        self.engine = None


@dataclass(frozen=True)
class Segment:
    revision: str
    chapter: int
    sentence: int
    text: str

    def key(self, provider: str, voice: str) -> str:
        return sha256(json.dumps([self.revision, self.chapter, self.sentence, self.text,
                                  provider, voice, "pcm-s16-v1"], ensure_ascii=False).encode()).hexdigest()


class CachedAudio(NamedTuple):
    path: Path
    duration: int
    words: tuple[WordCue, ...] = ()


class AudioCache:
    def __init__(self, directory: Path):
        self.directory = directory
        self.directory.mkdir(parents=True, exist_ok=True)
        self._validated = lru_cache(maxsize=256)(self._inspect)

    def paths(self, key: str):
        folder = self.directory / key
        return folder / "audio.wav", folder / "timing.json"

    def read(self, key: str) -> CachedAudio | None:
        audio, timing = self.paths(key)
        try:
            fingerprints = []
            for path in (audio, timing):
                stat = path.stat()
                fingerprints.append((stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns))
        except OSError:
            return None
        return self._validated(audio, timing, tuple(fingerprints))

    @staticmethod
    def _inspect(audio: Path, timing: Path, _fingerprints: tuple) -> CachedAudio | None:
        try:
            metadata = json.loads(timing.read_text())
            with wave.open(str(audio), "rb") as wav:
                frames = wav.getnframes()
                if wav.getnchannels() != 1 or wav.getsampwidth() != 2 or frames <= 0:
                    return None
                end = round(frames * 1000 / wav.getframerate())
                wav.setpos(frames - 1)
                if len(wav.readframes(1)) != 2:
                    return None
            if end <= 0 or end != metadata["end_ms"]:
                return None
            words = ()
            if metadata.get("precision") == "native":
                try:
                    words = validate_cues((WordCue(**word) for word in metadata["words"]), end)
                except (KeyError, TypeError, ValueError):
                    pass
            return CachedAudio(audio, end, words)
        except (AttributeError, EOFError, KeyError, OSError, TypeError, ValueError, wave.Error):
            return None

    def render(self, provider: Provider, segment: Segment, voice: str) -> CachedAudio:
        key = segment.key(provider.identity, voice)
        cached = self.read(key)
        if cached:
            return cached
        audio, timing = self.paths(key)
        with TemporaryDirectory(prefix=".audio-", dir=self.directory) as temp:
            work = Path(temp) / key
            work.mkdir()
            generated_words = provider.render(segment.text, voice, work / "audio.wav")
            with wave.open(str(work / "audio.wav"), "rb") as wav:
                duration = round(wav.getnframes() * 1000 / wav.getframerate())
            if duration <= 0:
                raise ValueError("The narrator produced an empty audio segment.")
            words = validate_cues(generated_words or (), duration)
            (work / "timing.json").write_text(json.dumps({
                "start_ms": 0, "end_ms": duration, "precision": "native" if words else "sentence",
                "words": [asdict(word) for word in words], "revision": segment.revision,
            }))
            if audio.parent.exists():
                # Only the generation worker writes entries. The invalid entry above can be replaced.
                shutil.rmtree(audio.parent)
            work.rename(audio.parent)
        return CachedAudio(audio, duration, words)

    def stats(self) -> tuple[int, int]:
        entries = list(self.directory.glob("*/audio.wav"))
        return len(entries), sum(file.stat().st_size for file in entries if file.exists())

    def pin(self, key: str):
        path = self.directory / key
        if path.is_dir():
            (path / "keep").touch()

    def remove_book(self, revision: str, chapters: str, provider: str):
        remaining = {entry.name for entry in self.directory.iterdir()}
        if not remaining:
            return
        for chapter, content in enumerate(json.loads(chapters)):
            for sentence, text in enumerate(content["sentences"]):
                segment = Segment(revision, chapter, sentence, text)
                for voice in VOICES:
                    key = segment.key(provider, voice)
                    if key in remaining:
                        shutil.rmtree(self.directory / key)
                        remaining.remove(key)
                if not remaining:
                    return

    def remove_revision(self, revision: str):
        for entry in self._entries():
            try:
                metadata = json.loads((entry / "timing.json").read_text())
            except (FileNotFoundError, ValueError):
                continue
            if isinstance(metadata, dict) and metadata.get("revision") == revision:
                shutil.rmtree(entry)

    def relocate(self, parent: Path) -> Path:
        """Publish a verified copy while the active cache is still intact."""
        source = self.directory.resolve()
        parent = parent.resolve(strict=True)
        if parent.is_relative_to(source):
            raise ValueError("Choose a folder outside the current audio cache.")
        destination = parent / "LibreListen Audio"
        number = 2
        while destination.exists() or destination.is_symlink():
            destination = parent / f"LibreListen Audio {number}"
            number += 1
        with TemporaryDirectory(prefix=".librelisten-audio-", dir=parent) as stage:
            copied = AudioCache(Path(stage) / "audio")
            for entry in self._entries():
                if self.read(entry.name) is None:
                    if (entry / "keep").exists():
                        raise ValueError("An offline download is damaged. Repair it before moving the cache.")
                    continue
                folder = copied.directory / entry.name
                folder.mkdir()
                names = ["audio.wav", "timing.json"]
                if (entry / "keep").is_file():
                    names.append("keep")
                for name in names:
                    original, clone = entry / name, folder / name
                    shutil.copy2(original, clone)
                    with original.open("rb") as first, clone.open("rb") as second:
                        if file_digest(first, "sha256").digest() != file_digest(second, "sha256").digest():
                            raise OSError("Audio cache verification failed")
                if copied.read(entry.name) is None:
                    raise OSError("Copied audio could not be read")
            copied.directory.rename(destination)
        return destination

    def _entries(self):
        return [entry for entry in self.directory.iterdir()
                if re.fullmatch(r"[0-9a-f]{64}", entry.name) and entry.is_dir() and not entry.is_symlink()]

    def retire(self):
        for entry in self._entries():
            shutil.rmtree(entry)

    def trim(self, limit: int, protected: set[str]):
        entries = []
        for audio in self.directory.glob("*/audio.wav"):
            stat = audio.stat()
            entries.append((stat.st_size, stat.st_mtime, audio.parent))
        size = sum(entry[0] for entry in entries)
        for length, _, folder in sorted(entries, key=lambda item: item[1]):
            if size <= limit:
                break
            if folder.name not in protected and not (folder / "keep").exists():
                shutil.rmtree(folder)
                size -= length
