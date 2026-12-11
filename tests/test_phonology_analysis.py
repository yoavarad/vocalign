"""ydk:test:phonology/analysis.unit core cases, with only the SoundTool stubbed."""

from collections.abc import Callable

import pytest
from pydantic import ValidationError

from vocalign.phonology import (
    Phonology,
    SoundTool,
    Syllable,
    ToolName,
    WordForm,
    normalize_line,
    split_syllables,
)

STRESS = chr(0x02C8)
GLOTTAL_STOP = chr(0x0294)


def ipa(ascii_phonemes: str) -> str:
    """Write test phonemes in ASCII: ' is the stress mark, ? the glottal stop."""
    return ascii_phonemes.replace("'", STRESS).replace("?", GLOTTAL_STOP)


class RecordingTool:
    """Stub SoundTool: records every call and answers with hand-written phonemes."""

    def __init__(self, answer: Callable[[str], str]) -> None:
        self.answer = answer
        self.calls: list[str] = []

    def name(self) -> ToolName:
        """Tool id."""
        return "renikud"

    def phonemize_line(self, text: str) -> str:
        """Record the call and answer."""
        self.calls.append(text)
        return ipa(self.answer(text))


def fixed(output: str) -> RecordingTool:
    return RecordingTool(lambda _text: output)


def shape(form: WordForm) -> str:
    """Render a form in test ASCII as dotted syllables, e.g. ʃa.'lom."""
    return ".".join(
        ("'" if syllable.stressed else "")
        + syllable.phonemes.replace(GLOTTAL_STOP, "?")
        for syllable in form.syllables
    )


def test_stub_satisfies_sound_tool_protocol() -> None:
    tool: SoundTool = fixed("")
    assert tool.name() == "renikud"


# --- normalization (line-call rules 1-2) ---


def test_normalize_strips_niqqud_and_cantillation() -> None:
    assert normalize_line("שָׁלוֹם֑ עוֹלָם") == "שלום עולם"


def test_normalize_turns_maqaf_into_space_and_collapses_spaces() -> None:
    assert normalize_line("  כל־יום \t  טוב\n") == "כל יום טוב"


def test_normalize_drops_tokens_without_hebrew_letter_keeps_attached_punctuation() -> (
    None
):
    assert normalize_line("שלום, - 123 עולם! ...") == "שלום, עולם!"


# --- one call per line (line-call rules 3-5) ---


def test_one_call_per_line_without_vowel_marks_and_maqaf_as_space() -> None:
    tool = fixed("ʃal'om ?ol'am t'ov k'ol j'om")
    line = "שָׁלוֹם עוֹלָם טוֹב כָּל־יוֹם"

    result = Phonology(tool).analyze_line(line)

    assert tool.calls == ["שלום עולם טוב כל יום"]
    assert "\n" not in tool.calls[0]
    assert result.text == line
    assert result.tool == "renikud"
    assert result.tool_output == ipa("ʃal'om ?ol'am t'ov k'ol j'om")
    assert len(result.words) == 5


def test_words_are_matched_to_tokens_by_position() -> None:
    tool = fixed("ʃal'om ?ol'am t'ov ʁots'e jaʁ'eaχ")
    result = Phonology(tool).analyze_line("שלום עולם טוב רוצה ירח")

    assert [w.written for w in result.words] == ["שלום", "עולם", "טוב", "רוצה", "ירח"]
    assert [shape(w.forms[0]) for w in result.words] == [
        "ʃa.'lom",
        "?o.'lam",
        "'tov",
        "ʁo.'tse",
        "ja.'ʁe.aχ",
    ]
    for word in result.words:
        assert word.readable
        assert word.unreadable_reason is None
        assert word.source == "tool"
        assert word.rhyme_sound is None
        assert len(word.forms) == 1
        assert word.forms[0].optional_dropped == 0


def test_count_mismatch_makes_every_word_unreadable() -> None:
    tool = fixed("ʃal'om ?ol'am t'ov ʁots'e")
    result = Phonology(tool).analyze_line("שלום עולם טוב רוצה ירח")

    assert len(tool.calls) == 1
    assert len(result.words) == 5
    for word in result.words:
        assert not word.readable
        assert word.unreadable_reason == "word_count_mismatch"
        assert word.forms == []


def test_punctuation_retry_applies_second_answer_to_that_word_only() -> None:
    def answer(text: str) -> str:
        if text == "שלום עולם!":
            return "ʃal'om ?olam!"
        # retry answer reads the other word differently: it must be ignored
        return "ʃ'alom ?ol'am"

    tool = RecordingTool(answer)
    result = Phonology(tool).analyze_line("שלום עולם!")

    assert tool.calls == ["שלום עולם!", "שלום עולם"]
    first, second = result.words
    assert shape(first.forms[0]) == "ʃa.'lom"
    assert second.written == "עולם!"
    assert second.readable
    assert shape(second.forms[0]) == "?o.'lam"


def test_no_retry_when_stressless_word_has_no_punctuation() -> None:
    tool = fixed("ʃal'om ?olam")
    result = Phonology(tool).analyze_line("שלום עולם")

    assert len(tool.calls) == 1
    assert result.words[1].unreadable_reason == "no_stress"


def test_retry_still_without_stress_leaves_word_unreadable() -> None:
    tool = RecordingTool(
        lambda text: "ʃal'om ?olam!" if "!" in text else "ʃal'om ?olam"
    )
    result = Phonology(tool).analyze_line("שלום עולם!")

    assert len(tool.calls) == 2
    assert result.words[1].unreadable_reason == "no_stress"


def test_retry_with_count_mismatch_keeps_first_answer() -> None:
    tool = RecordingTool(lambda text: "ʃal'om ?olam!" if "!" in text else "ʃal'om")
    result = Phonology(tool).analyze_line("שלום עולם!")

    assert len(tool.calls) == 2
    assert result.words[0].readable
    assert result.words[1].unreadable_reason == "no_stress"


def test_empty_line_makes_no_call() -> None:
    tool = fixed("")
    result = Phonology(tool).analyze_line(" 123 ")

    assert tool.calls == []
    assert result.words == []


def test_normalized_word_has_no_punctuation() -> None:
    tool = fixed("ʃal'om,")
    result = Phonology(tool).analyze_line("שָׁלוֹם,")
    assert len(tool.calls) == 1  # stress present: no punctuation retry
    assert result.words[0].written == "שלום,"
    assert result.words[0].normalized == "שלום"


# --- unreadable words (S-phonology AC4) ---


def test_no_vowel_word_is_unreadable() -> None:
    result = Phonology(fixed("ʃal'om ʃlm")).analyze_line("שלום שלמ")
    word = result.words[1]
    assert not word.readable
    assert word.unreadable_reason == "no_vowel"
    assert word.forms == []


def test_no_stress_word_is_unreadable() -> None:
    result = Phonology(fixed("ʃalom")).analyze_line("שלום")
    word = result.words[0]
    assert not word.readable
    assert word.unreadable_reason == "no_stress"
    assert word.forms == []


def test_stress_mark_after_last_vowel_is_no_stress() -> None:
    result = Phonology(fixed("ʃalom'")).analyze_line("שלום")
    assert result.words[0].unreadable_reason == "no_stress"


# --- syllable split (S-phonology AC2) ---


@pytest.mark.parametrize(
    ("token", "expected"),
    [
        ("ʃal'om", "ʃa.'lom"),
        ("bil?ad'ajχ", "bil.?a.'dajχ"),
        ("jaʁ'eaχ", "ja.'ʁe.aχ"),
        ("ʁots'e", "ʁo.'tse"),
        ("t'ov", "'tov"),
        ("'aba", "'a.ba"),
        ("matʃ'ik", "ma.'tʃik"),
        ("?adʒ'enda", "?a.'dʒen.da"),
        ("?atsm'i", "?ats.'mi"),
        ("ʃal'om!", "ʃa.'lom"),
    ],
)
def test_split_examples(token: str, expected: str) -> None:
    form = split_syllables(ipa(token))
    assert isinstance(form, WordForm)
    assert shape(form) == expected
    assert all(not s.prefix for s in form.syllables)


def test_split_returns_reason_for_no_vowel_and_no_stress() -> None:
    assert split_syllables(ipa("ʃlm")) == "no_vowel"
    assert split_syllables(ipa("ʃalom")) == "no_stress"


# --- entities ---


def test_word_form_requires_exactly_one_stressed_syllable() -> None:
    plain = Syllable(phonemes="ʃa", stressed=False, prefix=False)
    with pytest.raises(ValidationError):
        WordForm(syllables=[plain, plain], optional_dropped=0)
    with pytest.raises(ValidationError):
        WordForm(syllables=[], optional_dropped=0)


def test_entities_reject_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        Syllable.model_validate(
            {"phonemes": "ʃa", "stressed": True, "prefix": False, "extra": 1}
        )
