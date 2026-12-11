"""Kokoro CPU model management and content-addressed audio generation."""

from dataclasses import dataclass
from hashlib import file_digest, sha256
import importlib.util
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from typing import Protocol
from urllib.request import urlopen
import wave


MODEL_RELEASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
MODEL_FILES = {
    "kokoro-v1.0.int8.onnx": "6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb",
    "voices-v1.0.bin": "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
}
MODEL_ID = "kokoro-v1.0-int8-6e742170"
VOICES = {
    "af_heart": ("Heart", "English (US)", "en-us"),
    "af_bella": ("Bella", "English (US)", "en-us"),
    "bm_george": ("George", "English (UK)", "en-gb"),
}
SAMPLE = "The morning opened slowly, as though the trees were deciding how much of it to let through."


def verified_model(directory: Path) -> bool:
    try:
        for name, expected in MODEL_FILES.items():
            with (directory / name).open("rb") as stream:
                if file_digest(stream, "sha256").hexdigest() != expected:
                    return False
    except OSError:
        return False
    return True


def install_model(directory: Path, source: Path | None = None, cancelled=lambda: False, progress=lambda _: None):
    if verified_model(directory):
        return
    if directory.exists():
        raise ValueError("Remove the incomplete or modified model before reinstalling it.")
    directory.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="kokoro-", dir=directory.parent) as staging:
        staged = Path(staging) / "model"
        staged.mkdir()
        for index, name in enumerate(MODEL_FILES):
            input_stream = (source / name).open("rb") if source else urlopen(MODEL_RELEASE + name, timeout=20)
            with input_stream as stream, (staged / name).open("wb") as output:
                total = 0
                while chunk := stream.read(256 * 1024):
                    if cancelled():
                        raise InterruptedError("Model installation cancelled.")
                    total += len(chunk)
                    if total > 110 * 1024 * 1024:
                        raise ValueError("The model file was larger than expected.")
                    output.write(chunk)
                    progress(index * 50 + min(49, total // (2 * 1024 * 1024)))
        if not verified_model(staged):
            raise ValueError("The Kokoro model files did not match the expected checksums.")
        if cancelled():
            raise InterruptedError("Model installation cancelled.")
        staged.rename(directory)


class Provider(Protocol):
    identity: str

    def available(self) -> bool: ...
    def render(self, text: str, voice: str, output: Path) -> None: ...
    def close(self) -> None: ...


class KokoroCPU:
    identity = MODEL_ID

    def __init__(self, model_dir: Path):
        self.directory = model_dir
        self.engine = None

    def available(self) -> bool:
        return importlib.util.find_spec("kokoro_onnx") is not None and all(
            (self.directory / name).is_file() for name in MODEL_FILES
        )

    def render(self, text: str, voice: str, output: Path):
        if not self.available():
            raise ValueError("Install the CPU narration dependencies and Kokoro model files in Voice Studio.")
        import numpy as np
        import onnxruntime

        if self.engine is None:
            from kokoro_onnx import Kokoro

            if not verified_model(self.directory):
                raise ValueError("The installed Kokoro files did not pass their integrity check.")
            onnxruntime.disable_telemetry_events()
            model, voices = (self.directory / name for name in MODEL_FILES)
            session = onnxruntime.InferenceSession(str(model), providers=["CPUExecutionProvider"])
            self.engine = Kokoro.from_session(session, str(voices))

        samples, rate = self.engine.create(text, voice=voice, lang=VOICES[voice][2], speed=1.0)
        if not samples.size or not np.isfinite(samples).all():
            raise ValueError("The narrator returned invalid audio.")
        with wave.open(str(output), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(rate)
            wav.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())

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


class AudioCache:
    def __init__(self, directory: Path):
        self.directory = directory
        self.directory.mkdir(parents=True, exist_ok=True)

    def paths(self, key: str):
        folder = self.directory / key
        return folder / "audio.wav", folder / "timing.json"

    def read(self, key: str) -> tuple[Path, int] | None:
        audio, timing = self.paths(key)
        try:
            metadata = json.loads(timing.read_text())
            with wave.open(str(audio), "rb") as wav:
                end = round(wav.getnframes() * 1000 / wav.getframerate())
                assert wav.getnchannels() == 1 and wav.getsampwidth() == 2
            if end <= 0 or end != metadata["end_ms"]:
                return None
            return audio, end
        except (AssertionError, EOFError, KeyError, OSError, TypeError, ValueError, wave.Error):
            return None

    def render(self, provider: Provider, segment: Segment, voice: str) -> tuple[Path, int]:
        key = segment.key(provider.identity, voice)
        cached = self.read(key)
        if cached:
            return cached
        audio, timing = self.paths(key)
        with TemporaryDirectory(prefix=".audio-", dir=self.directory) as temp:
            work = Path(temp) / key
            work.mkdir()
            provider.render(segment.text, voice, work / "audio.wav")
            with wave.open(str(work / "audio.wav"), "rb") as wav:
                duration = round(wav.getnframes() * 1000 / wav.getframerate())
            if duration <= 0:
                raise ValueError("The narrator produced an empty audio segment.")
            (work / "timing.json").write_text(json.dumps({"start_ms": 0, "end_ms": duration, "precision": "sentence"}))
            if audio.parent.exists():
                # Only the generation worker writes entries. The invalid entry above can be replaced.
                shutil.rmtree(audio.parent)
            work.rename(audio.parent)
        return audio, duration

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
