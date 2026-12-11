"""ydk:test:phonology/analysis.unit: optional forms, prefixes, overrides, rhyme sound.

Only the SoundTool is stubbed; rules and override lookup run for real.
"""

import json
from pathlib import Path

import pytest

from vocalign.phonology import (
    Phonology,
    RhymeSound,
    Suffix,
    ToolName,
    WordForm,
    WordSounds,
)
from vocalign.song import PronunciationOverride, parse_song

FIXTURES = Path(__file__).parent / "fixtures" / "song"
STRESS = chr(0x02C8)
GLOTTAL_STOP = chr(0x0294)


def ipa(ascii_phonemes: str) -> str:
    """Write test phonemes in ASCII: ' is the stress mark, ? the glottal stop."""
    return ascii_phonemes.replace("'", STRESS).replace("?", GLOTTAL_STOP)


class RecordingTool:
    """Stub SoundTool: records every call and answers one fixed output."""

    def __init__(self, output: str) -> None:
        self.output = output
        self.calls: list[str] = []

    def name(self) -> ToolName:
        """Tool id."""
        return "renikud"

    def phonemize_line(self, text: str) -> str:
        """Record the call and answer."""
        self.calls.append(text)
        return ipa(self.output)


def fixed(output: str) -> RecordingTool:
    return RecordingTool(output)


def shape(form: WordForm) -> str:
    """Render a form in test ASCII as dotted syllables, e.g. ʃa.'lom."""
    return ".".join(
        ("'" if syllable.stressed else "")
        + syllable.phonemes.replace(GLOTTAL_STOP, "?")
        for syllable in form.syllables
    )


def word(written: str, token: str) -> WordSounds:
    """Analyse a one-word line on a stub that answers token."""
    return Phonology(fixed(token)).analyze_line(written).words[0]


def shapes(sounds: WordSounds) -> list[str]:
    return [shape(form) for form in sounds.forms]


def prefixes(sounds: WordSounds) -> list[list[bool]]:
    return [[s.prefix for s in form.syllables] for form in sounds.forms]


def override(
    hebrew: str,
    forms: list[str],
    line_id: str | None = None,
    prefix_syllable: bool | None = None,
) -> PronunciationOverride:
    return PronunciationOverride(
        word=hebrew,
        line_id=line_id,
        forms=tuple(ipa(f) for f in forms),
        prefix_syllable=prefix_syllable,
    )


# --- optional syllables (S-phonology AC2) ---


def test_furtive_patah_with_het_adds_merged_form() -> None:
    sounds = word("ירח", "jaʁ'eaχ")
    assert shapes(sounds) == ["ja.'ʁe.aχ", "ja.'ʁeaχ"]
    assert [f.optional_dropped for f in sounds.forms] == [0, 1]


def test_furtive_patah_with_ayin_and_glottal_stop() -> None:
    sounds = word("שומע", "ʃom'ea?")
    assert shapes(sounds) == ["ʃo.'me.a?", "ʃo.'mea?"]


def test_furtive_patah_needs_spelling_ending_in_het_or_ayin() -> None:
    assert shapes(word("ירא", "jaʁ'eaχ")) == ["ja.'ʁe.aχ"]


def test_furtive_patah_needs_no_consonant_before_final_a() -> None:
    assert shapes(word("שמח", "sam'eaχ")) == ["sa.'me.aχ", "sa.'meaχ"]
    assert shapes(word("מלח", "m'elaχ")) == ["'me.laχ"]


def test_vocal_shva_drops_initial_e() -> None:
    sounds = word("נשמה", "neʃam'a")
    assert shapes(sounds) == ["ne.ʃa.'ma", "nʃa.'ma"]
    assert [f.optional_dropped for f in sounds.forms] == [0, 1]
    assert prefixes(sounds) == [[False, False, False], [False, False]]


@pytest.mark.parametrize(
    ("hebrew", "token", "expected"),
    [
        ("אני", "?an'i", "?a.'ni"),  # glottal stop excluded, no hataf rule
        ("חלום", "χal'om", "χa.'lom"),  # hataf: no rule
        ("שקט", "ʃ'eket", "'ʃe.ket"),  # first syllable stressed
        ("הלך", "hel'eχ", "he.'leχ"),  # h excluded
        ("דדה", "ded'a", "de.'da"),  # same consonant
        ("נאה", "ne'a", "ne.'a"),  # no consonant before second vowel
        ("נמשך", "nimʃ'aχ", "nim.'ʃaχ"),  # first syllable has a coda
        ("נשים", "naʃ'im", "na.'ʃim"),  # vowel is not e
    ],
)
def test_no_optional_form_without_rule(hebrew: str, token: str, expected: str) -> None:
    assert shapes(word(hebrew, token)) == [expected]


def test_rules_combine_into_at_most_four_forms_in_order() -> None:
    sounds = word("מנצח", "menats'eaχ")
    assert shapes(sounds) == [
        "me.na.'tse.aχ",
        "me.na.'tseaχ",
        "mna.'tse.aχ",
        "mna.'tseaχ",
    ]
    assert [f.optional_dropped for f in sounds.forms] == [0, 1, 1, 2]


# --- prefix syllables (S-phonology AC2) ---


def test_prefix_letter_marks_only_first_unstressed_syllable() -> None:
    sounds = word("ואהבתי", "veah'avti")
    assert shapes(sounds) == ["ve.a.'hav.ti"]
    assert prefixes(sounds) == [[True, False, False, False]]


def test_prefix_only_on_forms_that_keep_the_prefix_vowel() -> None:
    sounds = word("מנצח", "menats'eaχ")
    # forms 3 and 4 dropped the vocal shva: the prefix merged into "mna"
    assert prefixes(sounds) == [
        [True, False, False, False],
        [True, False, False],
        [False, False, False],
        [False, False],
    ]


def test_one_syllable_word_has_no_prefix() -> None:
    assert prefixes(word("בו", "b'o")) == [[False]]


def test_stressed_first_syllable_has_no_prefix() -> None:
    assert prefixes(word("ושם", "v'eʃem")) == [[False, False]]


def test_first_letter_alone_decides_prefix() -> None:
    # Known error direction: a stem letter from the prefix set still counts.
    assert prefixes(word("שלום", "ʃal'om")) == [[True, False]]
    assert prefixes(word("עולם", "?ol'am")) == [[False, False]]


# --- overrides (S-phonology AC3) ---


def fixture_song_overrides() -> tuple[PronunciationOverride, ...]:
    data = json.loads((FIXTURES / "valid.json").read_text(encoding="utf-8"))
    return parse_song(data).pronunciation_overrides


def test_line_scoped_override_wins_on_its_line_song_wide_elsewhere() -> None:
    overrides = fixture_song_overrides()
    phonology = Phonology(fixed("ʃ'alom t'ov"))

    on_line = phonology.analyze_line("שלום טוב", overrides, "v1-l2").words[0]
    other = phonology.analyze_line("שלום טוב", overrides, "v1-l1").words[0]
    no_line = phonology.analyze_line("שלום טוב", overrides, None).words[0]

    assert on_line.source == "override"
    assert shapes(on_line) == ["ʃa.'lo.em"]
    assert prefixes(on_line) == [[False, False, False]]
    for sounds in (other, no_line):
        assert sounds.source == "override"
        assert shapes(sounds) == ["ʃa.'lom", "'ʃlom"]
        assert [f.optional_dropped for f in sounds.forms] == [0, 1]


def test_without_overrides_the_tool_answer_is_used() -> None:
    sounds = Phonology(fixed("ʃal'om")).analyze_line("שלום", (), None).words[0]
    assert sounds.source == "tool"


def test_override_forms_are_used_as_given_without_rules() -> None:
    overrides = [override("ירח", ["ja.'ʁe.aχ"])]
    sounds = Phonology(fixed("jaʁ'eaχ")).analyze_line("ירח", overrides).words[0]
    assert sounds.source == "override"
    assert shapes(sounds) == ["ja.'ʁe.aχ"]


def test_override_matches_normalized_word_and_skips_retry() -> None:
    tool = fixed("ʃalom!")
    overrides = [override("שלום", ["ʃa.'lom"])]
    sounds = Phonology(tool).analyze_line("שָׁלוֹם!", overrides).words[0]
    assert len(tool.calls) == 1
    assert sounds.readable
    assert sounds.written == "שלום!"
    assert shapes(sounds) == ["ʃa.'lom"]


def test_override_makes_unreadable_word_readable() -> None:
    overrides = [override("טוב", ["'tov"])]
    result = Phonology(fixed("ʃal'om")).analyze_line("שלום טוב", overrides)
    assert [w.readable for w in result.words] == [False, True]
    assert result.words[1].unreadable_reason is None
    assert result.words[1].rhyme_sound is not None


def test_override_prefix_syllable_replaces_rule() -> None:
    forced_on = [override("עולם", ["?o.'lam"], prefix_syllable=True)]
    forced_off = [override("ואהבתי", ["ve.a.'hav.ti"], prefix_syllable=False)]
    by_rule = [override("ואהבתי", ["ve.a.'hav.ti", "'vav.ti"])]

    on = Phonology(fixed("x")).analyze_line("עולם", forced_on).words[0]
    off = Phonology(fixed("x")).analyze_line("ואהבתי", forced_off).words[0]
    rule = Phonology(fixed("x")).analyze_line("ואהבתי", by_rule).words[0]

    assert prefixes(on) == [[True, False]]
    assert prefixes(off) == [[False, False, False, False]]
    assert prefixes(rule) == [[True, False, False, False], [False, False]]
    assert [f.optional_dropped for f in rule.forms] == [0, 2]


def test_forced_prefix_skips_one_syllable_and_merged_prefix_forms() -> None:
    one = [override("עולם", ["?o.'lam", "'?lam"], prefix_syllable=True)]
    merged = [override("להבין", ["le.ha.'vin", "lha.'vin"], prefix_syllable=True)]

    on_one = Phonology(fixed("x")).analyze_line("עולם", one).words[0]
    on_merged = Phonology(fixed("x")).analyze_line("להבין", merged).words[0]

    assert prefixes(on_one) == [[True, False], [False]]
    single = [override("בו", ["b'o"], prefix_syllable=True)]
    on_single = Phonology(fixed("x")).analyze_line("בו", single).words[0]
    assert prefixes(on_single) == [[False]]
    assert prefixes(on_merged) == [[True, False, False], [False, False]]


def test_prefix_rule_skips_override_form_with_merged_prefix() -> None:
    by_rule = [override("להבין", ["le.ha.'vin", "lha.'vin"])]
    sounds = Phonology(fixed("x")).analyze_line("להבין", by_rule).words[0]
    assert prefixes(sounds) == [[True, False, False], [False, False]]


# --- rhyme sound (S-phonology AC5) ---


@pytest.mark.parametrize(
    ("hebrew", "token", "expected"),
    [
        ("ילדים", "jelad'im", ("im", "d", "a", False, "im")),
        ("שירים", "ʃiʁ'im", ("im", "ʁ", "i", False, "im")),
        ("שלום", "ʃal'om", ("om", "l", "a", False, None)),
        ("שם", "ʃ'am", ("am", "ʃ", "", False, None)),
        ("לי", "l'i", ("i", "l", "", True, None)),
        ("אני", "?an'i", ("i", "n", "a", True, None)),
        ("רחה", "ʁaχ'a", ("a", "χ", "a", True, None)),
        ("אבא", "'aba", ("aba", "", "", False, None)),
        ("כתבנו", "kat'avnu", ("avnu", "t", "a", False, "nu")),
        ("בנות", "ban'ot", ("ot", "n", "a", False, "ot")),
        ("מלכות", "malχ'ut", ("ut", "χ", "a", False, "ut")),
        ("אהבתי", "?ah'avti", ("avti", "h", "a", False, "ti")),
        ("אכלתם", "?aχal'tem", ("em", "t", "a", False, "tem")),
        ("אכלתן", "?aχal'ten", ("en", "t", "a", False, "ten")),
        ("ילדית", "jald'it", ("it", "d", "a", False, "it")),
        ("ירח", "jaʁ'eaχ", ("eaχ", "ʁ", "a", False, None)),
        ("שנו", "ʃ'eno", ("eno", "ʃ", "", False, None)),  # spelled נו, sounds no
        ("ביט", "b'it", ("it", "b", "", False, None)),  # sounds it, other spelling
    ],
)
def test_rhyme_sound_fields(
    hebrew: str, token: str, expected: tuple[str, str, str, bool, Suffix | None]
) -> None:
    tail, onset, previous_vowel, is_open, suffix = expected
    assert word(hebrew, token).rhyme_sound == RhymeSound(
        tail=tail,
        onset=onset,
        previous_vowel=previous_vowel,
        open=is_open,
        suffix=suffix,
    )


def test_rhyme_sound_uses_override_spoken_form() -> None:
    overrides = [override("שלום", ["ʃa.'lo.em", "ʃa.'lom"])]
    sounds = Phonology(fixed("x")).analyze_line("שלום", overrides).words[0]
    assert sounds.rhyme_sound == RhymeSound(
        tail="oem", onset="l", previous_vowel="a", open=False, suffix=None
    )


def test_unreadable_word_has_no_rhyme_sound() -> None:
    assert word("שלום", "ʃalom").rhyme_sound is None


# --- optional-form rules v2 (ADR 0010): shva restore, guards, drop count ---


def test_vocal_shva_restore_adds_the_full_form() -> None:
    sounds = word("זמן", "zm'an")
    assert shapes(sounds) == ["'zman", "ze.'man"]
    assert [f.optional_dropped for f in sounds.forms] == [1, 0]


def test_restore_keeps_the_rest_of_the_word() -> None:
    sounds = word("ספרים", "sfaʁ'im")
    assert shapes(sounds) == ["sfa.'ʁim", "se.fa.'ʁim"]
    assert [f.optional_dropped for f in sounds.forms] == [1, 0]


def test_restore_treats_an_affricate_as_one_consonant() -> None:
    assert shapes(word("צפר", "tsf'aʁ")) == ["'tsfaʁ", "tse.'faʁ"]
    assert shapes(word("צא", "ts'a")) == ["'tsa"]


@pytest.mark.parametrize(
    ("hebrew", "full", "contracted"),
    [
        ("זמן", "ze'man", "zm'an"),
        ("נשמה", "neʃam'a", "nʃam'a"),
        ("ספרים", "sefaʁ'im", "sfaʁ'im"),
        ("מנצח", "menats'eaχ", "mnats'eaχ"),
        ("לבד", "lev'ad", "lv'ad"),
    ],
)
def test_both_tool_answers_give_the_same_forms_and_drop_counts(
    hebrew: str, full: str, contracted: str
) -> None:
    def cost(sounds: WordSounds) -> list[tuple[str, int, list[bool]]]:
        return sorted(
            (shape(f), f.optional_dropped, [s.prefix for s in f.syllables])
            for f in sounds.forms
        )

    from_full, from_contracted = word(hebrew, full), word(hebrew, contracted)
    assert cost(from_full) == cost(from_contracted)
    assert min(f.optional_dropped for f in from_contracted.forms) == 0


def test_contracted_answer_with_furtive_patah_orders_forms() -> None:
    sounds = word("מנצח", "mnats'eaχ")
    # spoken first, then by syllable-count difference, then V3 before V1
    assert shapes(sounds) == [
        "mna.'tse.aχ",
        "me.na.'tseaχ",
        "mna.'tseaχ",
        "me.na.'tse.aχ",
    ]
    assert [f.optional_dropped for f in sounds.forms] == [1, 1, 2, 0]


def test_restored_syllable_takes_the_prefix_spelling_rule() -> None:
    sounds = word("לבד", "lv'ad")
    assert shapes(sounds) == ["'lvad", "le.'vad"]
    assert prefixes(sounds) == [[False], [True, False]]


def test_merged_prefix_is_never_marked_whichever_form_was_spoken() -> None:
    sounds = word("מנצח", "mnats'eaχ")
    assert prefixes(sounds) == [
        [False, False, False],
        [True, False, False],
        [False, False],
        [True, False, False, False],
    ]


@pytest.mark.parametrize(
    ("hebrew", "token", "expected"),
    [
        ("דדה", "dd'a", "'dda"),  # same consonant
        ("מאד", "m?'od", "'m?od"),  # second consonant glottal stop
        ("נהר", "nh'aʁ", "'nhaʁ"),  # second consonant h
        ("הלך", "hl'eχ", "'hleχ"),  # first consonant h
        ("דירה", "dʁ'a", "'dʁa"),  # second letter yod
        ("סוכה", "sχ'a", "'sχa"),  # second letter a single vav
        ("סטריפ", "stʁ'ip", "'stʁip"),  # three consonants
        ("דרג\u05f3", "dʁ'ag", "'dʁag"),  # geresh marks a loanword
        ("ד'רג", "dʁ'ag", "'dʁag"),  # apostrophe typed for a geresh
        ("ד\u2019רג", "dʁ'ag", "'dʁag"),  # right single quote typed for a geresh
    ],
)
def test_no_restore_under_a_guard(hebrew: str, token: str, expected: str) -> None:
    assert shapes(word(hebrew, token)) == [expected]


def test_doubled_vav_is_a_consonant_and_allows_restore() -> None:
    assert shapes(word("סווג", "sv'eg")) == ["'sveg", "se.'veg"]


@pytest.mark.parametrize(
    ("hebrew", "token", "expected"),
    [
        ("מאוד", "me?'od", "me.'?od"),  # second consonant glottal stop
        ("נהר", "neh'aʁ", "ne.'haʁ"),  # second consonant h
        ("שירות", "ʃeʁ'ut", "ʃe.'ʁut"),  # second letter yod
        ("סוכה", "seχ'a", "se.'χa"),  # second letter a single vav
        ("תסה", "tes'a", "te.'sa"),  # dropping would make an affricate
    ],
)
def test_no_drop_under_a_guard(hebrew: str, token: str, expected: str) -> None:
    assert shapes(word(hebrew, token)) == [expected]


def test_closing_quote_after_a_word_is_not_a_geresh() -> None:
    assert shapes(word("זמן'", "zm'an")) == ["'zman", "ze.'man"]
    assert shapes(word("זמן\u2019", "zm'an")) == ["'zman", "ze.'man"]


def test_geresh_does_not_block_the_drop() -> None:
    assert shapes(word("דרג\u05f3", "deʁ'ag")) == ["de.'ʁag", "'dʁag"]


def test_override_drop_count_is_from_its_fullest_form() -> None:
    by_override = [override("בריאות", ["bʁi.'?ut", "be.ʁi.'?ut"])]
    sounds = Phonology(fixed("x")).analyze_line("בריאות", by_override).words[0]
    assert [f.optional_dropped for f in sounds.forms] == [1, 0]
    assert prefixes(sounds) == [[False, False], [True, False, False]]
