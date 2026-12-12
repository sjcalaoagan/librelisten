from collections import namedtuple
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import wave

from librelisten.alignment import WordCue, map_phonemes, validate_cues
from librelisten.speech import AudioCache, Segment


Phone = namedtuple("Phone", "phoneme start end")


def phones(symbols):
    return [Phone(symbol, index / 100, (index + 1) / 100) for index, symbol in enumerate(symbols)]


class AlignmentTests(unittest.TestCase):
    def test_native_boundaries_preserve_source_expansion_and_code_points(self):
        text = "🌿 the 2.5"
        cues = map_phonemes(text, phones("ðə tu poɪnt faɪv"), lambda _: ["ði", "tu poɪnt faɪv"], 200)
        self.assertEqual([text[cue.start:cue.end] for cue in cues], ["the", "2.5"])
        self.assertEqual([(cue.start_ms, cue.end_ms) for cue in cues], [(0, 20), (30, 160)])

    def test_incomplete_and_invalid_mappings_fail_closed(self):
        self.assertEqual(map_phonemes("shore lamp", phones("shor"), lambda _: ["shor", "lamp"], 40), ())
        self.assertEqual(map_phonemes("red", phones("red"), lambda _: ["red"], 15), ())
        self.assertEqual(validate_cues([WordCue(0, 10, 0, 3), WordCue(5, 20, 4, 8)], 100), ())
        self.assertEqual(validate_cues([WordCue(0.0, 10, 0, 3)], 100), ())

    def test_old_timing_metadata_and_corrupt_pcm(self):
        with TemporaryDirectory() as directory:
            cache = AudioCache(Path(directory))
            key = Segment("fixture", 0, 0, "Hello.").key("test", "voice")
            audio, timing = cache.paths(key)
            audio.parent.mkdir()
            with wave.open(str(audio), "wb") as stream:
                stream.setparams((1, 2, 24_000, 0, "NONE", "not compressed"))
                stream.writeframes(b"\0\0" * 240)
            timing.write_text(json.dumps({"end_ms": 10, "precision": "sentence"}))
            self.assertEqual(cache.read(key).words, ())
            timing.write_text(json.dumps({"end_ms": 10, "precision": "native", "words": [
                {"start_ms": 0, "end_ms": 20, "start": 0, "end": 5},
            ]}))
            self.assertEqual(cache.read(key).words, ())
            audio.write_bytes(audio.read_bytes()[:-2])
            self.assertIsNone(cache.read(key))
            cache.pin(key)
            with TemporaryDirectory() as destination:
                with self.assertRaisesRegex(ValueError, "offline download is damaged"):
                    cache.relocate(Path(destination))
                self.assertEqual(list(Path(destination).iterdir()), [])
            self.assertTrue(audio.exists())
            self.assertTrue((audio.parent / "keep").exists())
