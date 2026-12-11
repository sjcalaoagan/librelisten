"""Measure Kokoro CPU inference against a short English corpus on Linux."""

import argparse
from importlib.metadata import version
import json
import os
from pathlib import Path
from resource import RUSAGE_SELF, getrusage
from statistics import median
from time import perf_counter


CORPUS = (
    "At the bend, the valley came into view all at once.",
    "The lake lay under a fine skin of mist, with the far shore only just visible.",
    "Mara set down her bag and waited.",
    "Somewhere across the water a branch cracked, and the sound reached us a little later than I expected.",
    "At 7:30 a.m., Dr. Chen measured 1.25 millimeters of rain.",
    "We listened for a second sound, but the valley had gone still again.",
    "By the time we reached the path, the last of the mist had lifted.",
    "Small stones flashed silver in the shallows.",
)


def benchmark(model: Path, voices: Path) -> dict:
    start = perf_counter()
    os.environ["ONNX_PROVIDER"] = "CPUExecutionProvider"

    import numpy as np
    import onnxruntime
    from kokoro_onnx import Kokoro

    onnxruntime.disable_telemetry_events()
    engine = Kokoro(str(model), str(voices))
    providers = engine.sess.get_providers()
    assert providers == ["CPUExecutionProvider"], providers
    initialized = perf_counter()

    samples = []
    for sentence in CORPUS:
        segment_started = perf_counter()
        audio, sample_rate, cues = engine.create_timed(sentence, voice="af_heart", speed=1.0, lang="en-us")
        available = perf_counter()
        duration = len(audio) / sample_rate
        assert duration > 0 and np.isfinite(audio).all() and np.max(np.abs(audio)) > .01
        assert all(0 <= cue.start <= cue.end <= duration + .001 for cue in cues)
        assert all(first.start <= second.start for first, second in zip(cues, cues[1:]))
        if not samples:
            first_audio = available - start
        elapsed = available - segment_started
        samples.append({
            "compute_seconds": round(elapsed, 3),
            "audio_seconds": round(duration, 3),
            "rtf": round(elapsed / duration, 3),
            "phoneme_cues": len(cues),
        })

    return {
        "model": model.name,
        "adapter": version("kokoro-onnx"),
        "onnxruntime": onnxruntime.__version__,
        "providers": providers,
        "init_seconds": round(initialized - start, 3),
        "first_audio_seconds": round(first_audio, 3),
        "median_warm_rtf": median(sample["rtf"] for sample in samples[1:]),
        "peak_rss_mib": round(getrusage(RUSAGE_SELF).ru_maxrss / 1024),
        "sample_rate": sample_rate,
        "has_timings": engine.has_timings,
        "samples": samples,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("voices", type=Path)
    args = parser.parse_args()
    print(json.dumps(benchmark(args.model, args.voices), indent=2))
