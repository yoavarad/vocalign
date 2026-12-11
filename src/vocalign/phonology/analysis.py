"""Line analysis (ydk:contract:phonology/Phonology).

Implements hebrew-phonology.md#analysing-a-line: steps 1, 2, 4 and 8 here, the rules
of steps 3, 5, 6 and 7 in vocalign.phonology.forms.
"""

from collections.abc import Sequence

from vocalign.phonology.entities import (
    LineSounds,
    UnreadableReason,
    WordForm,
    WordSounds,
)
from vocalign.phonology.forms import (
    mark_prefix,
    optional_forms,
    override_forms,
    rhyme_sound,
)
from vocalign.phonology.normalize import (
    normalize_line,
    strip_attached_punctuation,
    strip_punctuation,
)
from vocalign.phonology.sound_tool import SoundTool
from vocalign.phonology.syllables import split_syllables
from vocalign.song import PronunciationOverride, find_override


class Phonology:
    """Turns a Hebrew line into per-word sounds through one SoundTool."""

    def __init__(self, tool: SoundTool) -> None:
        self._tool = tool

    def analyze_line(
        self,
        text: str,
        overrides: Sequence[PronunciationOverride] = (),
        line_id: str | None = None,
    ) -> LineSounds:
        """Analyse one line: one tool call, two when the punctuation retry fires.

        A word with a matching override takes its forms (line scope beats song
        scope) and is reported with source "override"; pass no overrides to
        analyse with overrides disabled (the accuracy test).
        """
        words = normalize_line(text).split()
        matched = [
            find_override(overrides, strip_punctuation(w), line_id) for w in words
        ]
        output = self._tool.phonemize_line(" ".join(words)) if words else ""
        tokens = output.split()
        if len(tokens) != len(words):
            results: list[WordForm | UnreadableReason] = ["word_count_mismatch"] * len(
                words
            )
        else:
            results = [split_syllables(token) for token in tokens]
            self._retry_swallowed_stress(words, results, matched)
        return LineSounds(
            text=text,
            tool=self._tool.name(),
            tool_output=output,
            words=[
                _word_sounds(w, r, o)
                for w, r, o in zip(words, results, matched, strict=True)
            ],
        )

    def _retry_swallowed_stress(
        self,
        words: list[str],
        results: list[WordForm | UnreadableReason],
        matched: list[PronunciationOverride | None],
    ) -> None:
        """Resend the line without punctuation on words whose stress went missing.

        Only those words take the retry's answer; a retry with the wrong count
        is ignored. Words with an override never need it.
        """
        retry = [
            i
            for i, (word, result) in enumerate(zip(words, results, strict=True))
            if result == "no_stress"
            and strip_attached_punctuation(word) != word
            and matched[i] is None
        ]
        if not retry:
            return
        line = " ".join(
            strip_attached_punctuation(word) if i in retry else word
            for i, word in enumerate(words)
        )
        tokens = self._tool.phonemize_line(line).split()
        if len(tokens) != len(words):
            return
        for i in retry:
            results[i] = split_syllables(tokens[i])


def _word_sounds(
    word: str,
    result: WordForm | UnreadableReason,
    override: PronunciationOverride | None,
) -> WordSounds:
    normalized = strip_punctuation(word)
    if override is not None:
        forms = override_forms(override)
        source = "override"
    elif isinstance(result, str):
        return WordSounds(
            written=word,
            normalized=normalized,
            readable=False,
            unreadable_reason=result,
            forms=[],
            source="tool",
        )
    else:
        forms = optional_forms(result, normalized, word)
        source = "tool"
    prefix_syllable = override.prefix_syllable if override is not None else None
    forms = mark_prefix(forms, normalized, prefix_syllable)
    return WordSounds(
        written=word,
        normalized=normalized,
        readable=True,
        forms=forms,
        source=source,
        rhyme_sound=rhyme_sound(forms[0], normalized),
    )
