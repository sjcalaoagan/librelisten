"""Map model timing to source text without estimating missing word boundaries."""

from dataclasses import dataclass
import re
import unicodedata


# Treat contractions, hyphenated words, times and decimals as one source span.
SOURCE_WORD = re.compile(r"[^\W_]+(?:[’'.:,-][^\W_]+)*")
WEAK_FORMS = {
    "a": ("ə", "eɪ"), "the": ("ðə", "ði", "ðiː"), "to": ("tə", "tu", "tuː"),
    "of": ("əv", "ʌv"), "and": ("ənd", "ænd", "ən"), "for": ("fə", "fɚ", "fɔɹ", "fɔːɹ"),
    "as": ("əz", "æz"), "was": ("wəz", "wʌz", "wɒz"), "at": ("ət", "æt"),
    "that": ("ðət", "ðæt"), "from": ("fɹəm", "fɹʌm", "fɹɒm"),
}


@dataclass(frozen=True)
class WordCue:
    start_ms: int
    end_ms: int
    start: int
    end: int


def _phonetic(character: str) -> bool:
    return character not in "ˈˌ" and not character.isspace() and not unicodedata.category(character).startswith("P")


def map_phonemes(text: str, native, phonemize, duration: int) -> tuple[WordCue, ...]:
    """Use native times only when the phoneme stream verifies a unique source mapping."""
    words = list(SOURCE_WORD.finditer(text))
    phones = [cue for cue in native if _phonetic(cue.phoneme)]
    if not words or not phones:
        return ()
    sounds = "".join(cue.phoneme for cue in phones)
    if len(sounds) != len(phones):
        return ()
    pronunciations = phonemize([word.group() for word in words])
    if len(pronunciations) != len(words):
        return ()

    # Retain at most two paths per offset: two complete paths mean the mapping is ambiguous.
    paths: dict[int, list[tuple[int, ...]]] = {0: [()]}
    for word, pronunciation in zip(words, pronunciations):
        expected = "".join(char for char in pronunciation if _phonetic(char))
        options = {expected, *WEAK_FORMS.get(word.group().casefold(), ())} - {""}
        next_paths: dict[int, list[tuple[int, ...]]] = {}
        for offset, prefixes in paths.items():
            for option in options:
                if sounds.startswith(option, offset):
                    end = offset + len(option)
                    matches = next_paths.setdefault(end, [])
                    matches.extend((prefix + (end,)) for prefix in prefixes[:2 - len(matches)])
        if not next_paths:
            return ()
        paths = next_paths
    complete = paths.get(len(phones), [])
    if len(complete) != 1:
        return ()

    cues = []
    offset = 0
    for word, end in zip(words, complete[0]):
        cues.append(WordCue(round(phones[offset].start * 1000), round(phones[end - 1].end * 1000),
                            word.start(), word.end()))
        offset = end
    return validate_cues(cues, duration)


def validate_cues(cues, duration: int) -> tuple[WordCue, ...]:
    previous_time = previous_end = 0
    valid = []
    for cue in cues:
        if any(type(value) is not int for value in (cue.start_ms, cue.end_ms, cue.start, cue.end)):
            return ()
        if not (previous_time <= cue.start_ms < cue.end_ms <= duration
                and previous_end <= cue.start < cue.end):
            return ()
        previous_time, previous_end = cue.end_ms, cue.end
        valid.append(cue)
    return tuple(valid)
