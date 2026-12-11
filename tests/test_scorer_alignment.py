"""Syllable placement with granted bends (ydk:req:scorer/syllable-count rules 2,
3 and 5; ydk:req:song/bend-kinds; ydk:req:scorer/bend-penalty).

Words are fixed WordSounds, as a stub phonology would return them.
"""

import inspect
import itertools
import statistics
import time

from vocalign.phonology import Syllable, WordForm, WordSounds
from vocalign.scorer import (
    LineRules,
    check_line,
    enumerate_form_combinations,
    load_preset,
)
from vocalign.scorer.alignment import (
    AppliedBend,
    Fit,
    count_delta,
    count_range,
    iter_fits,
)
from vocalign.scorer.forms import Combination
from vocalign.song import Line, Note, Slot, parse_song
from vocalign.song.model import BendKind, Strength
from vocalign.song.validity import STRESS

PRESET = load_preset()
_SOUNDS = itertools.cycle(c + v for c in "tkmnsrlpdgbvfzh" for v in "aiuoe")


def slot(
    strength: Strength = "normal",
    bends: tuple[BendKind, ...] = (),
    phrase_start: bool = False,
    pitch: int = 60,
    notes: int = 1,
) -> Slot:
    return Slot(
        english_syllable="la",
        notes=tuple(
            Note(pitch=pitch, onset=float(k), length=0.5) for k in range(notes)
        ),
        strength=strength,
        phrase_start=phrase_start,
        bends=bends,
    )


def line(*slots: Slot) -> Line:
    return Line(id="l1", english="la la", slots=slots)


def word(*syllable_counts: int) -> WordSounds:
    """A readable word; form k has syllable_counts[k] syllables, k dropped."""
    forms = [
        WordForm(
            syllables=[
                Syllable(phonemes=next(_SOUNDS), stressed=index == 0, prefix=False)
                for index in range(count)
            ],
            optional_dropped=k,
        )
        for k, count in enumerate(syllable_counts)
    ]
    return WordSounds(
        written="w", normalized="w", readable=True, forms=forms, source="tool"
    )


def plain(count: int) -> Line:
    return line(*(slot() for _ in range(count)))


def fits(
    song_line: Line, words: list[WordSounds], combinations: list[Combination]
) -> list[Fit]:
    return list(iter_fits(song_line, words, combinations, PRESET))


def bend_kinds(fit: Fit) -> list[str]:
    return [bend.kind for bend in fit.bends]


def test_plain_slots_take_one_syllable_each_in_order() -> None:
    words = [word(2), word(2)]
    found = fits(plain(4), words, [(0, 0)])
    assert len(found) == 1
    fit = found[0]
    assert [a.kind for a in fit.assignments] == ["normal"] * 4
    assert fit.bends == ()
    assert [a.word_index for a in fit.assignments] == [0, 0, 1, 1]
    expected = [
        STRESS + s.phonemes if s.stressed else s.phonemes
        for w in words
        for s in w.forms[0].syllables
    ]
    assert [a.syllable for a in fit.assignments] == expected
    stressed = [(a.syllable or "")[:1] == STRESS for a in fit.assignments]
    assert stressed == [True, False, True, False]
    assert count_delta(plain(4), words, [(0, 0)]) == 0


def test_wrong_count_without_bends_has_no_fit_and_signed_delta() -> None:
    over = [word(3), word(2)]
    assert fits(plain(4), over, [(0, 0)]) == []
    assert count_delta(plain(4), over, [(0, 0)]) == 1
    under = [word(2), word(1)]
    assert fits(plain(4), under, [(0, 0)]) == []
    assert count_delta(plain(4), under, [(0, 0)]) == -1


def test_only_the_combination_with_the_right_count_fits() -> None:
    words = [word(3, 2), word(2)]
    found = fits(plain(4), words, [(0, 0), (1, 0)])
    assert [fit.combination for fit in found] == [(1, 0)]
    assert count_delta(plain(4), words, [(0, 0), (1, 0)]) == 0


def test_split_sings_two_syllables_on_one_slot() -> None:
    song_line = line(slot(), slot(), slot("strong", bends=("split",)), slot())
    found = fits(song_line, [word(3), word(2)], [(0, 0)])
    assert len(found) == 1
    on_two = [(a.kind, a.strength) for a in found[0].assignments if a.slot_index == 2]
    assert on_two == [("split_first", "strong"), ("split_second", "weak")]
    assert found[0].bends == (AppliedBend(kind="split", slot_index=2, penalty=1.0),)


def test_split_cannot_take_two_extra_syllables() -> None:
    song_line = line(slot(), slot(), slot("strong", bends=("split",)), slot())
    words = [word(3), word(3)]
    assert fits(song_line, words, [(0, 0)]) == []
    assert count_delta(song_line, words, [(0, 0)]) == 1


def merge_line() -> Line:
    return line(slot(), slot(bends=("merge_next",)), slot("strong"), slot())


def test_merge_next_sings_one_syllable_over_two_slots() -> None:
    found = fits(merge_line(), [word(3)], [(0,)])
    assert len(found) == 1
    assignments = found[0].assignments
    assert [a.slot_index for a in assignments] == [0, 1, 3]
    assert (assignments[1].kind, assignments[1].strength) == ("merged", "strong")
    assert found[0].bends == (
        AppliedBend(kind="merge_next", slot_index=1, penalty=1.0),
    )


def test_merge_next_cannot_lose_two_syllables() -> None:
    assert fits(merge_line(), [word(2)], [(0,)]) == []
    assert count_delta(merge_line(), [word(2)], [(0,)]) == -1


def pickup_add_line() -> Line:
    return line(slot(phrase_start=True, bends=("pickup_add",)), slot(), slot(), slot())


def test_pickup_add_sings_a_weak_syllable_before_the_slot() -> None:
    words = [word(3), word(2)]
    found = fits(pickup_add_line(), words, [(0, 0)])
    assert len(found) == 1
    first, second = found[0].assignments[:2]
    assert (first.kind, first.slot_index, first.strength) == ("pickup_added", 0, "weak")
    assert (second.kind, second.slot_index) == ("normal", 0)
    assert first.syllable == STRESS + words[0].forms[0].syllables[0].phonemes
    assert found[0].bends == (
        AppliedBend(kind="pickup_add", slot_index=0, penalty=1.5),
    )


def test_pickup_add_cannot_take_two_extra_syllables() -> None:
    words = [word(3), word(3)]
    assert fits(pickup_add_line(), words, [(0, 0)]) == []
    assert count_delta(pickup_add_line(), words, [(0, 0)]) == 1


def pickup_drop_line() -> Line:
    return line(
        slot("weak", bends=("pickup_drop",), phrase_start=True), slot(), slot(), slot()
    )


def test_pickup_drop_leaves_the_slot_silent() -> None:
    found = fits(pickup_drop_line(), [word(3)], [(0,)])
    assert len(found) == 1
    dropped = found[0].assignments[0]
    assert (dropped.slot_index, dropped.kind) == (0, "dropped")
    assert dropped.word_index is None
    assert dropped.syllable is None
    assert found[0].bends == (
        AppliedBend(kind="pickup_drop", slot_index=0, penalty=1.5),
    )


def test_pickup_drop_cannot_lose_two_syllables() -> None:
    assert fits(pickup_drop_line(), [word(2)], [(0,)]) == []
    assert count_delta(pickup_drop_line(), [word(2)], [(0,)]) == -1


def test_split_and_merge_next_never_combine_on_one_slot() -> None:
    song_line = line(slot(bends=("split", "merge_next")), slot())
    two = fits(song_line, [word(2)], [(0,)])
    assert [bend_kinds(fit) for fit in two] == [[]]
    assert [a.kind for a in two[0].assignments] == ["normal", "normal"]
    three = fits(song_line, [word(3)], [(0,)])
    assert [bend_kinds(fit) for fit in three] == [["split"]]


def test_split_and_pickup_drop_never_combine_on_one_slot() -> None:
    song_line = line(
        slot("weak", bends=("split", "pickup_drop"), phrase_start=True), slot()
    )
    assert count_range(song_line.slots) == (1, 3)
    for count in (1, 2, 3):
        found = fits(song_line, [word(count)], [(0,)])
        assert found
        for fit in found:
            assert not {"split", "pickup_drop"} <= set(bend_kinds(fit))


def test_bend_penalties_sum_over_used_bends() -> None:
    song_line = line(
        slot(phrase_start=True, bends=("pickup_add",)),
        slot(),
        slot(bends=("split",)),
        slot(),
    )
    found = fits(song_line, [word(3), word(3)], [(0, 0)])
    assert len(found) == 1
    assert bend_kinds(found[0]) == ["pickup_add", "split"]
    assert sum(bend.penalty for bend in found[0].bends) == 2.5


def test_every_fit_is_returned_in_placement_order() -> None:
    song_line = line(slot(), slot(bends=("split",)), slot(bends=("split",)))
    found = fits(song_line, [word(4)], [(0,)])
    assert [[b.slot_index for b in fit.bends] for fit in found] == [[2], [1]]


def test_count_delta_takes_smallest_miss_and_earlier_on_ties() -> None:
    assert count_delta(plain(4), [word(6, 2)], [(0,), (1,)]) == 2
    assert count_delta(plain(4), [word(7, 3)], [(0,), (1,)]) == -1


def test_count_range_uses_every_granted_bend() -> None:
    song_line = line(
        slot("weak", bends=("pickup_add", "pickup_drop"), phrase_start=True),
        slot(bends=("split",)),
        slot(bends=("merge_next",)),
        slot(),
    )
    assert count_range(song_line.slots) == (2, 6)


def test_iter_fits_is_lazy() -> None:
    found = iter_fits(plain(2), [word(2)], [(0,)], PRESET)
    assert inspect.isgenerator(found)
    assert next(found).combination == (0,)


def generated_line() -> Line:
    """20 slots in 2 phrases granting every bend kind, a few per line.

    Fits grow exponentially with granted bends that cancel out (a line granting
    every legal bend on every slot has ~10^5 fits), so this fixture grants a
    realistic handful: 4 that add a syllable, 2 that remove one.
    """
    rest = (slot(notes=2),) * 6
    first = (
        slot("weak", bends=("pickup_add",), phrase_start=True, notes=2),
        slot("strong", bends=("split",)),
        slot(bends=("merge_next",), pitch=62, notes=2),
        slot(pitch=62, notes=2),
        *rest,
    )
    second = (
        slot("weak", bends=("pickup_add", "pickup_drop"), phrase_start=True),
        slot("strong", bends=("split",)),
        slot(notes=2),
        slot(notes=2),
        *rest,
    )
    song_line = line(*first, *second)
    song = parse_song(
        {
            "format_version": 1,
            "title": "generated",
            "voice": {"singer": "male", "addressee": "female"},
            "sections": [
                {
                    "id": "s1",
                    "name": "verse",
                    "lines": [song_line.model_dump(mode="json")],
                }
            ],
        }
    )
    return song.sections[0].lines[0]


def timed(song_line: Line, words: list[WordSounds]) -> tuple[float, LineRules]:
    """Form combinations, alignment search and rule evaluation (no phonology)."""
    start = time.perf_counter()
    combinations = enumerate_form_combinations(
        words, PRESET.max_form_combinations
    ).combinations
    rules = check_line(song_line, words, combinations, PRESET)
    return time.perf_counter() - start, rules


def test_line_latency_stays_within_budget() -> None:
    """ydk:nfr:scorer/line-latency."""
    song_line = generated_line()
    small = [word(5, 4) for _ in range(4)]
    runs = [timed(song_line, small) for _ in range(50)]
    assert all(rules.syllable_count == "pass" for _, rules in runs)
    assert statistics.quantiles([t for t, _ in runs], n=20)[-1] <= 0.100
    large = [word(3, 2) for _ in range(8)]
    runs = [timed(song_line, large) for _ in range(50)]
    assert all(rules.syllable_count == "pass" for _, rules in runs)
    assert max(t for t, _ in runs) <= 2.0
