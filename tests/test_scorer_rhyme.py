"""Rhyme grades and group scoring (ydk:test:scorer/rhyme.unit, S-scorer AC4).

Rhyme sounds are hand-built from invented words; rhyme grading is never mocked.
"""

import pytest

from vocalign.phonology import RhymeSound
from vocalign.phonology.entities import Suffix
from vocalign.scorer import grade_rhyme, load_preset, score_rhyme_groups
from vocalign.song import Song

CHI = chr(0x03C7)
UVULAR_R = chr(0x0281)
SCRIPT_G = chr(0x0261)
SH = chr(0x0283)


def sound(
    tail: str, onset: str, previous_vowel: str = "", suffix: Suffix | None = None
) -> RhymeSound:
    return RhymeSound(
        tail=tail,
        onset=onset,
        previous_vowel=previous_vowel,
        open=len(tail) == 1 and tail in "aeiou",
        suffix=suffix,
    )


# Rhyme sounds of invented words, named by their syllables (stressed one in caps).
YE_LA_DIM = sound("im", "d", "a", "im")
SHI_RIM = sound("im", UVULAR_R, "i", "im")
SHA_LOM = sound("om", "l", "a")
CHA_LOM = sound("om", "l", "a")
O_LAM = sound("am", "l", "o")
SHAM = sound("am", SH)
LI = sound("i", "l")
A_NI = sound("i", "n", "a")
KA_TAV_NU = sound("avnu", "t", "a", "nu")
HA_LACH_NU = sound("a" + CHI + "nu", "l", "a", "nu")
RA_CHA = sound("a", CHI, "a")
ZE_CHA = sound("a", CHI, "e")


@pytest.mark.parametrize(
    ("a", "b", "grade"),
    [
        (YE_LA_DIM, SHI_RIM, "weak"),
        (SHA_LOM, CHA_LOM, "rich"),
        (O_LAM, SHAM, "plain"),
        (LI, A_NI, "none"),
        (KA_TAV_NU, HA_LACH_NU, "weak"),
        (RA_CHA, ZE_CHA, "plain"),
    ],
)
def test_grade_examples(a: RhymeSound, b: RhymeSound, grade: str) -> None:
    assert grade_rhyme(a, b) == grade
    assert grade_rhyme(b, a) == grade


def test_open_tail_needs_matching_consonant_before_it() -> None:
    assert grade_rhyme(sound("a", "d", "o"), sound("a", "d", "e")) == "plain"
    assert grade_rhyme(sound("a", "d", "o"), sound("a", "l", "e")) == "none"


def test_rich_step_back_for_open_tail_is_the_previous_vowel() -> None:
    assert grade_rhyme(sound("a", CHI, "e"), sound("a", CHI, "e")) == "rich"


def test_rich_step_back_for_closed_tail_is_the_onset() -> None:
    assert grade_rhyme(sound("am", "l", "o"), sound("am", "l", "e")) == "rich"


def test_sound_classes_are_mapped_before_comparing() -> None:
    assert grade_rhyme(sound("ax", "l"), sound("a" + CHI, "l")) == "rich"
    assert grade_rhyme(sound("ar", "g"), sound("a" + UVULAR_R, SCRIPT_G)) == "rich"


def test_shared_suffix_with_matching_onset_reaches_past_suffix() -> None:
    # a-DIM / me-DIM: the match "dim" goes beyond the suffix "im".
    assert grade_rhyme(sound("im", "d", "a", "im"), sound("im", "d", "e", "im")) == (
        "rich"
    )


def test_open_suffix_match_only_inside_suffix_is_weak() -> None:
    # she-la-NU / ka-mo-NU: only "nu" matches, the previous vowels differ.
    assert grade_rhyme(sound("u", "n", "a", "nu"), sound("u", "n", "o", "nu")) == (
        "weak"
    )
    assert grade_rhyme(sound("u", "n", "a", "nu"), sound("u", "n", "a", "nu")) == (
        "rich"
    )


def test_different_suffixes_are_not_weak() -> None:
    assert grade_rhyme(sound("im", "d", "a", "im"), sound("ot", "d", "a", "ot")) == (
        "none"
    )


def test_tail_match_without_suffix_and_different_onsets_is_plain() -> None:
    assert grade_rhyme(sound("im", "d"), sound("im", UVULAR_R)) == "plain"


def test_empty_steps_back_do_not_make_rich() -> None:
    assert grade_rhyme(sound("a", "l"), sound("a", "l")) == "plain"
    assert grade_rhyme(sound("am", ""), sound("am", "")) == "plain"


# Group scoring.


def _slot() -> dict[str, object]:
    return {
        "english_syllable": "la",
        "notes": [{"pitch": 60, "onset": 0.0, "length": 0.5}],
        "strength": "strong",
        "phrase_start": True,
    }


def song(*sections: list[tuple[str, str | None]]) -> Song:
    """A song whose sections hold lines given as (line id, rhyme group)."""
    return Song.model_validate(
        {
            "format_version": 1,
            "title": "Invented",
            "voice": {"singer": "male", "addressee": "female"},
            "sections": [
                {
                    "id": f"s{index}",
                    "name": f"Section {index}",
                    "lines": [
                        {"id": line_id, "english": "la", "rhyme_group": group}
                        | {"slots": [_slot()]}
                        for line_id, group in lines
                    ],
                }
                for index, lines in enumerate(sections, start=1)
            ],
        }
    )


THREE_LINE_A = song([("l1", "A"), ("l2", "A"), ("l3", "A"), ("l4", None)])
PRESET = load_preset()


def test_group_grade_is_lowest_pair() -> None:
    # l1/l2 rich; l3 has no suffix, so l1/l3 and l2/l3 are plain.
    endings = {
        "l1": sound("im", "d", "a", "im"),
        "l2": sound("im", "d", "e", "im"),
        "l3": sound("im", UVULAR_R, "i"),
        "l4": LI,
    }
    groups, warnings = score_rhyme_groups(THREE_LINE_A, endings, PRESET)
    assert len(groups) == 1
    group = groups[0]
    assert (group.section_id, group.group) == ("s1", "A")
    assert group.line_ids == ["l1", "l2", "l3"]
    assert group.pair_grades == ["rich", "plain", "plain"]
    assert (group.grade, group.dropped, group.penalty) == ("plain", False, 0.5)
    assert warnings == []


def test_group_min_rich_plain_weak_is_weak_dropped_penalty_3() -> None:
    # l1/l2 rich (onsets match), l1/l3 weak (shared -im only), l2/l3 plain.
    endings = {
        "l1": sound("im", "d", "a", "im"),
        "l2": sound("im", "d", "e"),
        "l3": sound("im", UVULAR_R, "i", "im"),
    }
    groups, warnings = score_rhyme_groups(THREE_LINE_A, endings, PRESET)
    (group,) = groups
    assert group.pair_grades == ["rich", "weak", "plain"]
    assert group.grade == "weak"
    assert group.dropped is True
    assert group.penalty == 3
    assert [(w.code, w.line_id) for w in warnings] == [("dropped_rhyme", None)]
    assert warnings[0].message


def test_group_kept_at_minimum_has_no_warning() -> None:
    endings = {"l1": O_LAM, "l2": SHAM}
    groups, warnings = score_rhyme_groups(THREE_LINE_A, endings, PRESET)
    (group,) = groups
    assert group.line_ids == ["l1", "l2"]
    assert (group.grade, group.dropped, group.penalty) == ("plain", False, 0.5)
    assert warnings == []


def test_group_unreadable_line_left_out_with_warning() -> None:
    endings = {"l1": SHA_LOM, "l2": None, "l3": CHA_LOM}
    groups, warnings = score_rhyme_groups(THREE_LINE_A, endings, PRESET)
    (group,) = groups
    assert group.line_ids == ["l1", "l3"]
    assert group.pair_grades == ["rich"]
    assert (group.grade, group.dropped, group.penalty) == ("rich", False, 0)
    assert [(w.code, w.line_id) for w in warnings] == [("rhyme_line_unreadable", "l2")]


def test_group_with_one_scored_line_has_no_result() -> None:
    endings = {"l1": SHA_LOM, "l2": None}
    groups, warnings = score_rhyme_groups(THREE_LINE_A, endings, PRESET)
    assert groups == []
    assert [(w.code, w.line_id) for w in warnings] == [("rhyme_line_unreadable", "l2")]


def test_lines_absent_from_draft_are_left_out_silently() -> None:
    groups, warnings = score_rhyme_groups(THREE_LINE_A, {"l1": SHA_LOM}, PRESET)
    assert groups == []
    assert warnings == []


def test_none_grade_drops_with_none_penalty() -> None:
    groups, warnings = score_rhyme_groups(THREE_LINE_A, {"l1": LI, "l2": A_NI}, PRESET)
    (group,) = groups
    assert (group.grade, group.dropped, group.penalty) == ("none", True, 6)
    assert [w.code for w in warnings] == ["dropped_rhyme"]


def test_groups_are_per_section_and_in_song_order() -> None:
    model = song(
        [("a1", "B"), ("a2", "A"), ("a3", "B"), ("a4", "A")],
        [("b1", "A"), ("b2", "A")],
    )
    endings = {
        "a1": O_LAM,
        "a2": SHA_LOM,
        "a3": SHAM,
        "a4": CHA_LOM,
        "b1": LI,
        "b2": A_NI,
    }
    groups, _ = score_rhyme_groups(model, endings, PRESET)
    assert [(g.section_id, g.group, g.line_ids) for g in groups] == [
        ("s1", "B", ["a1", "a3"]),
        ("s1", "A", ["a2", "a4"]),
        ("s2", "A", ["b1", "b2"]),
    ]
    assert [g.grade for g in groups] == ["plain", "rich", "none"]


def test_dropped_rhyme_is_never_a_failure() -> None:
    # Scoring returns results; nothing raises for a dropped group.
    groups, _ = score_rhyme_groups(THREE_LINE_A, {"l1": LI, "l2": A_NI}, PRESET)
    assert groups[0].dropped is True
