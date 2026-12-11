"""Per-line analysis: LineScore status, kept text, unreadable lines and rank key
(ydk:req:scorer/locked-lines, ydk:req:scorer/kept-text,
ydk:req:scorer/failure-order, ydk:req:scorer/deferred-soft-scores,
ydk:req:phonology/unreadable-word; per-line cases of ydk:test:scorer/hard-rules.unit).

Invented two-section song; a stub phonology returns fixed word sounds per text.
"""

import itertools
from collections.abc import Sequence

import pytest

from vocalign.errors import EXIT_INVALID_INPUT
from vocalign.phonology import LineSounds, RhymeSound, Syllable, WordForm, WordSounds
from vocalign.scorer import (
    LineScore,
    analyse_draft,
    analyse_line,
    load_preset,
    score_line,
)
from vocalign.song import (
    Draft,
    DraftInvalid,
    Line,
    Note,
    PronunciationOverride,
    Section,
    Slot,
    Song,
)
from vocalign.song.model import BendKind, KeptText, Lock, Strength, Voice

PRESET = load_preset()
NOT_SCORED = ("story", "naturalness", "mood", "voice", "register")
_SOUNDS = itertools.cycle(c + v for c in "tkmnsrlpdgbvfzh" for v in "aiuoe")


def slot(
    strength: Strength = "normal",
    bends: tuple[BendKind, ...] = (),
    phrase_start: bool = False,
) -> Slot:
    return Slot(
        english_syllable="la",
        notes=(Note(pitch=60, onset=0.0, length=0.5),),
        strength=strength,
        bends=bends,
        phrase_start=phrase_start,
    )


def form(count: int, stress: int = 0, dropped: int = 0) -> WordForm:
    return WordForm(
        syllables=[
            Syllable(phonemes=next(_SOUNDS), stressed=i == stress, prefix=False)
            for i in range(count)
        ],
        optional_dropped=dropped,
    )


ENDING = RhymeSound(tail="a", onset="l", previous_vowel="", open=True)


def word(written: str, *forms: WordForm) -> WordSounds:
    return WordSounds(
        written=written,
        normalized=written.strip(",."),
        readable=True,
        forms=list(forms),
        source="tool",
        rhyme_sound=ENDING,
    )


def unreadable(written: str) -> WordSounds:
    return WordSounds(
        written=written,
        normalized=written,
        readable=False,
        unreadable_reason="no_vowel",
        forms=[],
        source="tool",
    )


class StubPhonology:
    """Fixed words per text; records each call."""

    def __init__(self, lines: dict[str, list[WordSounds]]) -> None:
        self.lines = lines
        self.calls: list[tuple[str, tuple[PronunciationOverride, ...], str | None]] = []

    def analyze_line(
        self,
        text: str,
        overrides: Sequence[PronunciationOverride] = (),
        line_id: str | None = None,
    ) -> LineSounds:
        """Return the fixed words for `text` and record the call."""
        self.calls.append((text, tuple(overrides), line_id))
        return LineSounds(
            text=text, tool="renikud", tool_output="", words=self.lines[text]
        )


def make_line(
    line_id: str,
    slots: Sequence[Slot],
    lock: Lock = "none",
    locked_hebrew: str | None = None,
    kept: tuple[KeptText, ...] = (),
) -> Line:
    return Line(
        id=line_id,
        english="la la la",
        slots=tuple(slots),
        lock=lock,
        locked_hebrew=locked_hebrew,
        kept_text=kept,
    )


def make_song(*sections: tuple[str, Sequence[Line]]) -> Song:
    return Song(
        format_version=1,
        title="Invented",
        voice=Voice(singer="male", addressee="female"),
        sections=tuple(
            Section(id=sid, name=sid, lines=tuple(lines)) for sid, lines in sections
        ),
        pronunciation_overrides=(PronunciationOverride(word="אב", forms=("a'b",)),),
    )


THREE = [slot(), slot(), slot()]


def test_fitting_draft_line_passes_with_every_field() -> None:
    song = make_song(("verse", [make_line("v1", THREE)]))
    phon = StubPhonology({"אב גד": [word("אב", form(1)), word("גד", form(2))]})

    analysis = analyse_line(song, "v1", "אב גד", PRESET, phon)
    score = analysis.score

    assert isinstance(score, LineScore)
    assert (score.line_id, score.section_id, score.hebrew) == ("v1", "verse", "אב גד")
    assert score.source == "draft"
    assert score.status == "pass"
    assert (score.syllable_count, score.phrase_boundary, score.stress) == (
        "pass",
        "pass",
        "pass",
    )
    assert score.count_delta == 0
    assert len(score.alignment) == 3
    assert score.forms_used == (0, 0)
    assert score.rank_key == (0, 0, 0, 0.0)
    assert score.warnings == ()
    assert analysis.ending == ENDING
    assert analysis.unreadable_words == ()
    assert analysis.kept_text_missing == ()
    assert analysis.search_truncated is False
    assert phon.calls == [("אב גד", song.pronunciation_overrides, "v1")]


def test_deferred_soft_scores_have_seven_keys_five_not_scored() -> None:
    split = [slot(bends=("split",)), slot()]
    song = make_song(("verse", [make_line("v1", split)]))
    phon = StubPhonology({"אב": [word("אב", form(3))]})

    score = score_line(song, "v1", "אב", PRESET, phon)

    assert set(score.soft) == {"bends", "stress", *NOT_SCORED}
    assert all(score.soft[key] == "not_scored" for key in NOT_SCORED)
    assert score.soft["bends"] == PRESET.bend_penalty["split"]
    assert score.soft["stress"] == 0.0
    assert score.soft_penalty == PRESET.bend_penalty["split"]
    assert score.rank_key[3] == score.soft_penalty


def test_count_failure_fails_draft_line() -> None:
    song = make_song(("verse", [make_line("v1", THREE)]))
    phon = StubPhonology({"אב": [word("אב", form(4))]})

    score = score_line(song, "v1", "אב", PRESET, phon)

    assert score.status == "fail"
    assert score.syllable_count == "fail"
    assert score.count_delta == 1
    assert score.phrase_boundary == score.stress == "not_evaluated"
    assert score.alignment == ()
    assert score.rank_key == (1, 0, 0, 0.0)


def test_hand_written_locked_line_too_long_is_accepted_locked() -> None:
    locked = make_line("c1", THREE, lock="hand_written", locked_hebrew="הו הו")
    song = make_song(("verse", [make_line("v1", THREE)]), ("chorus", [locked]))
    phon = StubPhonology({"הו הו": [word("הו", form(2)), word("הו", form(2))]})

    [analysis] = analyse_draft(song, Draft(format_version=1, lines={}), PRESET, phon)

    score = analysis.score
    assert (score.line_id, score.section_id) == ("c1", "chorus")
    assert score.hebrew == "הו הו"
    assert score.source == "locked_hand_written"
    assert score.status == "accepted_locked"
    assert score.syllable_count == "fail"
    assert score.count_delta == 1


def test_locked_candidate_breaking_a_rule_fails() -> None:
    locked = make_line("c1", THREE, lock="candidate", locked_hebrew="הו הו")
    song = make_song(("chorus", [locked]))
    phon = StubPhonology({"הו הו": [word("הו", form(2)), word("הו", form(2))]})

    [analysis] = analyse_draft(song, Draft(format_version=1, lines={}), PRESET, phon)

    assert analysis.score.source == "locked_candidate"
    assert analysis.score.status == "fail"


def test_locked_line_that_fits_passes() -> None:
    locked = make_line("c1", THREE, lock="hand_written", locked_hebrew="הו")
    song = make_song(("chorus", [locked]))
    phon = StubPhonology({"הו": [word("הו", form(3))]})

    [analysis] = analyse_draft(song, Draft(format_version=1, lines={}), PRESET, phon)

    assert analysis.score.status == "pass"


def test_missing_kept_text_is_recorded_and_status_kept() -> None:
    kept = KeptText(english="la", hebrew="גד הו", first_slot=0, slot_count=2)
    song = make_song(("verse", [make_line("v1", THREE, kept=(kept,))]))
    words = [word("גד", form(1)), word("אב", form(1)), word("הו", form(1))]
    phon = StubPhonology({"גד אב הו": words})

    analysis = analyse_line(song, "v1", "גד אב הו", PRESET, phon)

    assert analysis.kept_text_missing == ("גד הו",)
    assert analysis.score.status == "pass"


def test_present_kept_text_with_punctuation_is_found() -> None:
    kept = KeptText(english="la", hebrew="אב הו", first_slot=0, slot_count=2)
    song = make_song(("verse", [make_line("v1", THREE, kept=(kept,))]))
    words = [word("גד", form(1)), word("אב,", form(1)), word("הו.", form(1))]
    phon = StubPhonology({"גד אב, הו.": words})

    analysis = analyse_line(song, "v1", "גד אב, הו.", PRESET, phon)

    assert analysis.kept_text_missing == ()


def test_unreadable_line_has_no_verdict_and_sorts_last() -> None:
    song = make_song(("verse", [make_line("v1", THREE)]))
    phon = StubPhonology(
        {"אב גד הו": [word("אב", form(1)), unreadable("גד"), unreadable("הו")]}
    )

    analysis = analyse_line(song, "v1", "אב גד הו", PRESET, phon)
    score = analysis.score

    assert score.status == "unreadable"
    assert (score.syllable_count, score.phrase_boundary, score.stress) == (
        "not_evaluated",
        "not_evaluated",
        "not_evaluated",
    )
    assert score.count_delta is None
    assert score.alignment == score.bends == score.clashes == ()
    assert score.forms_used == ()
    assert score.rank_key[0] == 1000
    assert analysis.unreadable_words == ((1, "גד"), (2, "הו"))
    assert analysis.ending is None


def test_unreadable_locked_hand_written_line_is_unreadable() -> None:
    locked = make_line("c1", THREE, lock="hand_written", locked_hebrew="גד")
    song = make_song(("chorus", [locked]))
    phon = StubPhonology({"גד": [unreadable("גד")]})

    [analysis] = analyse_draft(song, Draft(format_version=1, lines={}), PRESET, phon)

    assert analysis.score.status == "unreadable"


def test_count_miss_sorts_after_two_strong_clashes() -> None:
    clashing = [slot("strong"), slot("strong"), slot("weak")]
    song = make_song(
        ("verse", [make_line("v1", clashing), make_line("v2", THREE)]),
    )
    phon = StubPhonology(
        {"אב": [word("אב", form(3, stress=2))], "גד": [word("גד", form(2))]}
    )

    clashes = score_line(song, "v1", "אב", PRESET, phon)
    short = score_line(song, "v2", "גד", PRESET, phon)

    assert clashes.status == short.status == "fail"
    assert clashes.rank_key[2] == 2
    assert short.count_delta == -1
    assert sorted([short, clashes], key=lambda s: s.rank_key) == [clashes, short]


def test_search_truncated_is_recorded() -> None:
    preset = PRESET.model_copy(update={"max_form_combinations": 1})
    song = make_song(("verse", [make_line("v1", THREE)]))
    phon = StubPhonology({"אב": [word("אב", form(3), form(2, dropped=1))]})

    analysis = analyse_line(song, "v1", "אב", preset, phon)

    assert analysis.search_truncated is True


def test_analyse_draft_scores_draft_and_locked_lines_once_in_song_order() -> None:
    locked = make_line("c1", THREE, lock="hand_written", locked_hebrew="הו")
    song = make_song(
        ("verse", [make_line("v1", THREE), make_line("v2", THREE)]),
        ("chorus", [locked, make_line("c2", THREE)]),
    )
    phon = StubPhonology(
        {
            "הו": [word("הו", form(3))],
            "אב": [word("אב", form(3))],
            "גד": [word("גד", form(3))],
        }
    )
    draft = Draft(format_version=1, lines={"c2": "גד", "v1": "אב"})

    analyses = analyse_draft(song, draft, PRESET, phon)

    assert [a.score.line_id for a in analyses] == ["v1", "c1", "c2"]
    assert [a.score.source for a in analyses] == [
        "draft",
        "locked_hand_written",
        "draft",
    ]
    assert [call[0] for call in phon.calls] == ["אב", "הו", "גד"]


def test_unknown_line_id_is_refused() -> None:
    song = make_song(("verse", [make_line("v1", THREE)]))

    with pytest.raises(ValueError, match="nope"):
        analyse_line(song, "nope", "אב", PRESET, StubPhonology({}))


def test_normal_clash_penalty_goes_to_stress_key() -> None:
    song = make_song(("verse", [make_line("v1", [slot("normal"), slot("weak")])]))
    phon = StubPhonology({"אב": [word("אב", form(2, stress=1))]})

    score = score_line(song, "v1", "אב", PRESET, phon)

    assert score.status == "pass"
    assert score.soft["stress"] == PRESET.normal_clash_penalty
    assert score.soft["bends"] == 0.0
    assert score.soft_penalty == PRESET.normal_clash_penalty


def test_hand_written_locked_line_with_strong_clash_is_accepted_locked() -> None:
    locked = make_line(
        "c1", [slot("strong"), slot("weak")], lock="hand_written", locked_hebrew="הו"
    )
    song = make_song(("chorus", [locked]))
    phon = StubPhonology({"הו": [word("הו", form(2, stress=1))]})

    [analysis] = analyse_draft(song, Draft(format_version=1, lines={}), PRESET, phon)

    assert analysis.score.syllable_count == "pass"
    assert analysis.score.stress == "fail"
    assert analysis.score.status == "accepted_locked"
    assert len(analysis.score.clashes) == 1


def test_rank_order_count_then_crossing_then_strong_then_unreadable_last() -> None:
    song = make_song(
        (
            "verse",
            [
                make_line("v1", [slot("strong"), slot("strong"), slot("weak")]),
                make_line("v2", [slot(), slot(phrase_start=True)]),
                make_line("v3", [slot()] * 6),
                make_line("v4", THREE),
            ],
        )
    )
    phon = StubPhonology(
        {
            "אב": [word("אב", form(3, stress=2))],
            "גד": [word("גד", form(2))],
            "הו": [word("הו", form(1))],
            "זה": [unreadable("זה")],
        }
    )
    clashes = score_line(song, "v1", "אב", PRESET, phon)
    crossing = score_line(song, "v2", "גד", PRESET, phon)
    miss = score_line(song, "v3", "הו", PRESET, phon)
    lost = score_line(song, "v4", "זה", PRESET, phon)

    assert crossing.rank_key[1] == 1
    assert miss.count_delta == -5
    ranked = sorted([lost, miss, crossing, clashes], key=lambda s: s.rank_key)
    assert ranked == [clashes, crossing, miss, lost]


def test_draft_naming_a_locked_line_is_refused() -> None:
    locked = make_line("c1", THREE, lock="hand_written", locked_hebrew="הו")
    song = make_song(("chorus", [locked, make_line("c2", THREE)]))
    draft = Draft(format_version=1, lines={"c1": "אב", "c2": "גד"})
    phon = StubPhonology({})

    with pytest.raises(DraftInvalid) as caught:
        analyse_draft(song, draft, PRESET, phon)

    error = caught.value
    assert error.exit_code == EXIT_INVALID_INPUT
    assert [d.pointer for d in error.details] == ["/lines/c1"]
    shown = " ".join([error.message, *error.problems])
    assert "c1" in shown
    assert not any(text in shown for text in ("הו", "אב", "גד"))
    assert phon.calls == []


@pytest.mark.parametrize("joiner", ["-", "־"])
def test_kept_text_joined_by_hyphen_or_maqaf_is_found(joiner: str) -> None:
    kept = KeptText(english="la", hebrew="אב הו", first_slot=0, slot_count=2)
    song = make_song(("verse", [make_line("v1", THREE, kept=(kept,))]))
    text = f"גד אב{joiner}הו"
    phon = StubPhonology({text: [word("גד", form(1)), word(f"אב{joiner}הו", form(2))]})

    analysis = analyse_line(song, "v1", text, PRESET, phon)

    assert analysis.kept_text_missing == ()
