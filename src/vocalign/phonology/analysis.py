"""Line analysis (ydk:contract:phonology/Phonology).

Implements hebrew-phonology.md#analysing-a-line steps 1, 2, 4 and 8. Overrides (step 3),
optional syllables (5), prefixes (6) and rhyme sound (7) come in T-phon-forms: overrides
go before the tool result in _word_sounds; the other rules extend the spoken form there.
"""

from vocalign.phonology.entities import (
    LineSounds,
    UnreadableReason,
    WordForm,
    WordSounds,
)
from vocalign.phonology.normalize import (
    normalize_line,
    strip_attached_punctuation,
    strip_punctuation,
)
from vocalign.phonology.sound_tool import SoundTool
from vocalign.phonology.syllables import split_syllables


class Phonology:
    """Turns a Hebrew line into per-word sounds through one SoundTool."""

    def __init__(self, tool: SoundTool) -> None:
        self._tool = tool

    def analyze_line(self, text: str) -> LineSounds:
        """Analyse one line: one tool call, two when the punctuation retry fires."""
        words = normalize_line(text).split()
        output = self._tool.phonemize_line(" ".join(words)) if words else ""
        tokens = output.split()
        if len(tokens) != len(words):
            results: list[WordForm | UnreadableReason] = ["word_count_mismatch"] * len(
                words
            )
        else:
            results = [split_syllables(token) for token in tokens]
            self._retry_swallowed_stress(words, results)
        return LineSounds(
            text=text,
            tool=self._tool.name(),
            tool_output=output,
            words=[_word_sounds(w, r) for w, r in zip(words, results, strict=True)],
        )

    def _retry_swallowed_stress(
        self, words: list[str], results: list[WordForm | UnreadableReason]
    ) -> None:
        """Resend the line without punctuation on words whose stress went missing.

        Only those words take the retry's answer; a retry with the wrong count
        is ignored.
        """
        retry = [
            i
            for i, (word, result) in enumerate(zip(words, results, strict=True))
            if result == "no_stress" and strip_attached_punctuation(word) != word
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


def _word_sounds(word: str, result: WordForm | UnreadableReason) -> WordSounds:
    if isinstance(result, str):
        return WordSounds(
            written=word,
            normalized=strip_punctuation(word),
            readable=False,
            unreadable_reason=result,
            forms=[],
            source="tool",
        )
    return WordSounds(
        written=word,
        normalized=strip_punctuation(word),
        readable=True,
        forms=[result],
        source="tool",
    )
