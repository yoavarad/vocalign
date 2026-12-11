"""Phrase-boundary and stress-clash rules and the cost-aware alignment search
(ydk:req:scorer/phrase-boundary, ydk:req:scorer/stress-clash,
ydk:req:scorer/syllable-count rules 4 and 5).

Words are fixed WordSounds, as a stub phonology would return them.
"""

import itertools
import random

import pytest

from vocalign.phonology import Syllable, WordForm, WordSounds
from vocalign.scorer import (
    LineRules,
    StressClash,
    check_line,
    count_delta,
    enumerate_form_combinations,
    evaluate,
    iter_fits,
    load_preset,
)
from vocalign.scorer.alignment import Fit, count_range
from vocalign.scorer.forms import Combination
from vocalign.song import Line, Note, Slot
from vocalign.song.model import BendKind, Strength

PRESET = load_preset()
STRENGTHS: list[Strength] = ["strong", "normal", "weak"]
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
        phrase_start=phrase_start,
        bends=bends,
    )


def line(*slots: Slot) -> Line:
    return Line(id="l1", english="la la", slots=slots)


def form(
    count: int, stress: int = 0, prefix: bool = False, dropped: int = 0
) -> WordForm:
    """`count` syllables, stressed at `stress`; the first is a prefix if asked."""
    return WordForm(
        syllables=[
            Syllable(
                phonemes=next(_SOUNDS),
                stressed=index == stress,
                prefix=prefix and index == 0,
            )
            for index in range(count)
        ],
        optional_dropped=dropped,
    )


def word(*forms: WordForm, written: str = "w") -> WordSounds:
    return WordSounds(
        written=written,
        normalized=written,
        readable=True,
        forms=list(forms),
        source="tool",
    )


def simple(
    count: int, stress: int = 0, prefix: bool = False, written: str = "w"
) -> WordSounds:
    return word(form(count, stress, prefix), written=written)


def check(
    song_line: Line,
    words: list[WordSounds],
    combinations: list[Combination] | None = None,
) -> LineRules:
    if combinations is None:
        combinations = [(0,) * len(words)]
    return check_line(song_line, words, combinations, PRESET)


def bends(rules: LineRules) -> list[tuple[str, int]]:
    return [(bend.kind, bend.slot_index) for bend in rules.bends]


# Phrase boundary


def test_word_across_a_phrase_start_fails() -> None:
    song_line = line(slot(), slot(), slot(), slot(phrase_start=True), slot(), slot())
    rules = check(song_line, [simple(2), simple(2), simple(2)])
    assert rules.syllable_count == "pass"
    assert rules.count_delta == 0
    assert rules.phrase_boundary == "fail"
    assert rules.crossing_words == (1,)


def test_bends_that_avoid_the_crossing_are_chosen() -> None:
    song_line = line(
        slot(),
        slot(bends=("split",)),
        slot("weak"),
        slot(phrase_start=True),
        slot(bends=("merge_next",)),
        slot(),
    )
    rules = check(song_line, [simple(2), simple(2), simple(2)])
    assert rules.phrase_boundary == "pass"
    assert rules.crossing_words == ()
    assert bends(rules) == [("split", 1), ("merge_next", 4)]
    assert [(a.slot_index, a.word_index) for a in rules.alignment] == [
        (0, 0),
        (1, 0),
        (1, 1),
        (2, 1),
        (3, 2),
        (4, 2),
    ]
    assert rules.soft_penalty == 2.0


def pickup_line() -> Line:
    return line(slot(), slot(), slot(phrase_start=True, bends=("pickup_add",)))


def test_word_ending_on_an_added_pickup_crosses() -> None:
    rules = check(pickup_line(), [simple(3), simple(1)])
    assert rules.alignment[2].kind == "pickup_added"
    assert rules.phrase_boundary == "fail"
    assert rules.crossing_words == (0,)


def test_word_starting_on_an_added_pickup_does_not_cross() -> None:
    rules = check(pickup_line(), [simple(2), simple(2)])
    assert rules.alignment[2].kind == "pickup_added"
    assert rules.phrase_boundary == "pass"
    assert rules.crossing_words == ()


# Stress


def test_unstressed_syllable_on_a_strong_slot_fails() -> None:
    rules = check(line(slot("strong"), slot()), [simple(2, stress=1, written="ab")])
    assert rules.stress == "fail"
    assert rules.clashes == (
        StressClash(
            word_index=0,
            word="ab",
            stressed_slot=1,
            clashing_slot=0,
            clashing_strength="strong",
            outcome="fail",
        ),
    )
    assert rules.soft_penalty == 0.0


def test_unstressed_syllable_on_a_normal_slot_costs_a_penalty() -> None:
    rules = check(line(slot(), slot("weak")), [simple(2, stress=1)])
    assert rules.stress == "pass"
    assert [(c.clashing_strength, c.outcome) for c in rules.clashes] == [
        ("normal", "penalty")
    ]
    assert rules.soft_penalty == 2.0


def test_prefix_syllable_never_clashes() -> None:
    rules = check(line(slot("strong"), slot("weak")), [simple(2, 1, prefix=True)])
    assert rules.stress == "pass"
    assert rules.clashes == ()


@pytest.mark.parametrize("strength", ["strong", "normal", "weak"])
def test_one_syllable_word_never_clashes(strength: Strength) -> None:
    rules = check(line(slot(strength), slot("strong")), [simple(1), simple(1)])
    assert rules.stress == "pass"
    assert rules.clashes == ()


def test_split_second_syllable_is_weak() -> None:
    rules = check(line(slot(bends=("split",))), [simple(2, stress=1)])
    assert rules.alignment[1].kind == "split_second"
    assert [(c.stressed_slot, c.clashing_slot, c.outcome) for c in rules.clashes] == [
        (0, 0, "penalty")
    ]


def test_merged_pair_takes_the_stronger_strength() -> None:
    song_line = line(slot(), slot("weak", bends=("merge_next",)), slot("strong"))
    rules = check(song_line, [simple(2, stress=1)])
    assert rules.alignment[1].kind == "merged"
    assert rules.clashes == ()
    assert rules.stress == "pass"


def test_added_pickup_is_weak() -> None:
    song_line = line(slot(phrase_start=True, bends=("pickup_add",)))
    rules = check(song_line, [simple(2, stress=0)])
    assert rules.alignment[0].kind == "pickup_added"
    assert [(c.clashing_strength, c.outcome) for c in rules.clashes] == [
        ("normal", "penalty")
    ]


# Count failure


def test_count_failure_skips_the_other_rules() -> None:
    plain4 = line(slot(), slot(), slot(), slot())
    over = check(plain4, [simple(3), simple(2)])
    assert over.syllable_count == "fail"
    assert over.count_delta == 1
    assert over.phrase_boundary == "not_evaluated"
    assert over.stress == "not_evaluated"
    assert over.alignment == ()
    assert over.bends == ()
    assert over.clashes == ()
    assert over.crossing_words == ()
    assert over.soft_penalty == 0.0
    assert over.forms_used == (0, 0)
    assert check(plain4, [simple(2), simple(1)]).count_delta == -1


def test_count_failure_reports_the_nearest_combination() -> None:
    plain4 = line(slot(), slot(), slot(), slot())
    words = [word(form(7), form(3, dropped=2))]
    rules = check(plain4, words, [(0,), (1,)])
    assert (rules.count_delta, rules.forms_used, rules.optional_dropped) == (
        -1,
        (1,),
        2,
    )
    tie = check(plain4, [word(form(6), form(2, dropped=2))], [(0,), (1,)])
    assert (tie.count_delta, tie.forms_used, tie.optional_dropped) == (2, (0,), 0)


# Tie-breaks (ydk:req:scorer/syllable-count rule 4)


def test_crossings_outrank_strong_clashes() -> None:
    song_line = line(
        slot(bends=("split",)),
        slot("strong", phrase_start=True),
        slot("weak", bends=("split",)),
    )
    rules = check(song_line, [simple(2, stress=1), simple(2, stress=1)])
    assert bends(rules) == [("split", 0)]
    assert rules.phrase_boundary == "pass"
    assert rules.stress == "fail"


def test_strong_clashes_outrank_soft_penalty() -> None:
    song_line = line(
        slot(bends=("split",)),
        slot("strong", bends=("merge_next",)),
        slot("weak"),
    )
    rules = check(song_line, [simple(1), simple(2, stress=1)])
    assert bends(rules) == [("split", 0), ("merge_next", 1)]
    assert rules.stress == "pass"
    assert rules.soft_penalty == 2.0


def test_soft_penalty_outranks_dropped_syllables() -> None:
    song_line = line(slot(bends=("split",)), slot())
    rules = check(song_line, [word(form(3), form(2, dropped=1))], [(0,), (1,)])
    assert rules.forms_used == (1,)
    assert rules.optional_dropped == 1
    assert rules.bends == ()


def test_dropped_syllables_outrank_earliest_bends() -> None:
    song_line = line(
        slot(bends=("merge_next",)), slot(), slot(), slot(bends=("split",))
    )
    rules = check(song_line, [word(form(5), form(3, dropped=2))], [(0,), (1,)])
    assert rules.forms_used == (0,)
    assert rules.optional_dropped == 0
    assert bends(rules) == [("split", 3)]


def test_earliest_bend_wins_among_equal_penalties() -> None:
    song_line = line(slot(), slot(bends=("split",)), slot(bends=("split",)))
    rules = check(song_line, [simple(4)])
    assert bends(rules) == [("split", 1)]


def test_full_tie_keeps_the_earlier_combination() -> None:
    words = [word(form(2), form(1, dropped=1)), word(form(2), form(1, dropped=1))]
    combinations = enumerate_form_combinations(words, 16).combinations
    assert combinations.index((1, 0)) < combinations.index((0, 1))
    rules = check(line(slot(), slot(), slot()), words, combinations)
    assert rules.forms_used == (1, 0)


def test_float_drift_in_soft_penalty_does_not_decide_a_tie() -> None:
    """0.1 + (0.1 + 0.1) != 0.3 in floats; rounding makes it a tie on penalty."""
    preset = PRESET.model_copy(
        update={
            "bend_penalty": {
                "split": 0.1,
                "merge_next": 1.0,
                "pickup_add": 1.0,
                "pickup_drop": 0.3,
            }
        }
    )
    song_line = line(
        slot("weak", phrase_start=True, bends=("pickup_drop",)),
        slot("weak", bends=("split",)),
        slot("weak", bends=("split",)),
        slot("weak", bends=("split",)),
        slot("weak"),
    )
    words = [word(form(8), form(4, dropped=4))]
    rules = check_line(song_line, words, [(0,), (1,)], preset)
    assert rules.forms_used == (0,)
    assert [b.kind for b in rules.bends] == ["split"] * 3
    assert rules.soft_penalty == 0.3


# Cross-check against brute force over every fit


def rules_key(rules: LineRules) -> tuple[object, ...]:
    return (
        len(rules.crossing_words),
        sum(c.outcome == "fail" for c in rules.clashes),
        rules.soft_penalty,
        rules.optional_dropped,
        tuple(bend.slot_index for bend in rules.bends),
    )


def brute_key(
    song_line: Line, words: list[WordSounds], combinations: list[Combination]
) -> tuple[object, ...]:
    keys = []
    for fit in iter_fits(song_line, words, combinations, PRESET):
        crossing, clashes = evaluate(song_line, words, fit)
        normal = sum(c.outcome == "penalty" for c in clashes)
        keys.append(
            (
                len(crossing),
                sum(c.outcome == "fail" for c in clashes),
                round(
                    sum(b.penalty for b in fit.bends)
                    + PRESET.normal_clash_penalty * normal,
                    9,
                ),
                sum(
                    words[w].forms[f].optional_dropped
                    for w, f in enumerate(fit.combination)
                ),
                tuple(b.slot_index for b in fit.bends),
            )
        )
    return min(keys)


CROSS_CHECK = [
    (
        line(
            slot("weak", phrase_start=True, bends=("pickup_add", "pickup_drop")),
            slot("strong", bends=("split",)),
            slot(bends=("merge_next",)),
            slot("weak"),
            slot("strong", phrase_start=True, bends=("pickup_add",)),
            slot("weak", bends=("split", "merge_next")),
            slot(),
        ),
        [
            word(form(3, stress=1), form(2, stress=1, dropped=1)),
            simple(2, stress=1, prefix=True),
            word(form(3, stress=2), form(2, stress=1, dropped=1)),
        ],
    ),
    (
        line(
            slot("strong", bends=("split",)),
            slot("weak", bends=("merge_next",)),
            slot("normal"),
            slot("normal", phrase_start=True, bends=("pickup_add", "split")),
            slot("strong"),
            slot("weak", bends=("split",)),
        ),
        [simple(3, stress=2), simple(1), simple(2), simple(3, stress=1)],
    ),
    (
        line(
            slot(phrase_start=True),
            slot("weak", bends=("split",)),
            slot("strong", bends=("split",)),
            slot("normal", phrase_start=True, bends=("pickup_add",)),
            slot("weak", bends=("merge_next",)),
            slot("strong"),
            slot("weak", bends=("pickup_drop",), phrase_start=True),
            slot("normal"),
        ),
        [
            word(form(4, stress=3), form(3, stress=2, dropped=1)),
            simple(2, stress=0),
            word(form(3, stress=0, prefix=True), form(2, stress=0, dropped=1)),
        ],
    ),
    (
        line(
            slot("normal", bends=("split",)),
            slot("strong", phrase_start=True, bends=("split", "pickup_add")),
            slot("weak", bends=("merge_next",)),
            slot("normal"),
            slot("strong", phrase_start=True),
        ),
        [simple(2, stress=1), simple(2, stress=0), simple(2, stress=1)],
    ),
]


@pytest.mark.parametrize(("song_line", "words"), CROSS_CHECK)
def test_search_matches_brute_force(song_line: Line, words: list[WordSounds]) -> None:
    combinations = enumerate_form_combinations(words, 64).combinations
    rules = check(song_line, words, combinations)
    assert rules.syllable_count == "pass"
    assert rules_key(rules) == brute_key(song_line, words, combinations)
    assert (len(rules.crossing_words) > 0) == (rules.phrase_boundary == "fail")


def random_line(rng: random.Random) -> Line:
    """3-7 slots granting only bends the song validity rules allow."""
    count = rng.randint(3, 7)
    starts = [k == 0 or rng.random() < 0.3 for k in range(count)]
    slots = []
    for k in range(count):
        strength: Strength = rng.choice(STRENGTHS)
        granted: list[BendKind] = []
        if rng.random() < 0.3:
            granted.append("split")
        if k + 1 < count and not starts[k + 1] and rng.random() < 0.3:
            granted.append("merge_next")
        if starts[k] and rng.random() < 0.4:
            granted.append("pickup_add")
        if starts[k] and strength == "weak" and rng.random() < 0.4:
            granted.append("pickup_drop")
        slots.append(slot(strength, tuple(granted), starts[k]))
    return line(*slots)


def random_word(rng: random.Random) -> WordSounds:
    count = rng.randint(1, 3)
    forms = [form(count, rng.randrange(count), rng.random() < 0.2)]
    if count > 1 and rng.random() < 0.4:
        forms.append(form(count - 1, rng.randrange(count - 1), dropped=1))
    return word(*forms)


def random_words(rng: random.Random, song_line: Line) -> list[WordSounds]:
    low, high = count_range(song_line.slots)
    target = rng.randint(max(1, low - 1), high + 1)
    words: list[WordSounds] = []
    while sum(len(w.forms[0].syllables) for w in words) < target:
        words.append(random_word(rng))
    return words


def first_best_fit(
    song_line: Line, words: list[WordSounds], combinations: list[Combination]
) -> Fit | None:
    best: tuple[tuple[object, ...], Fit] | None = None
    for fit in iter_fits(song_line, words, combinations, PRESET):
        crossing, clashes = evaluate(song_line, words, fit)
        normal = sum(c.outcome == "penalty" for c in clashes)
        key = (
            len(crossing),
            sum(c.outcome == "fail" for c in clashes),
            round(
                sum(b.penalty for b in fit.bends)
                + PRESET.normal_clash_penalty * normal,
                9,
            ),
            sum(
                words[w].forms[f].optional_dropped
                for w, f in enumerate(fit.combination)
            ),
            tuple(b.slot_index for b in fit.bends),
        )
        if best is None or key < best[0]:
            best = (key, fit)
    return None if best is None else best[1]


def test_search_matches_first_best_fit_on_random_lines() -> None:
    rng = random.Random(44)
    fitted = 0
    for _ in range(200):
        song_line = random_line(rng)
        words = random_words(rng, song_line)
        combinations = enumerate_form_combinations(words, 64).combinations
        rules = check(song_line, words, combinations)
        expected = first_best_fit(song_line, words, combinations)
        if expected is None:
            assert rules.syllable_count == "fail"
            assert rules.count_delta == count_delta(song_line, words, combinations)
            assert rules.phrase_boundary == "not_evaluated"
            assert rules.stress == "not_evaluated"
            assert rules.alignment == ()
            low, high = count_range(song_line.slots)
            misses = []
            for combination in combinations:
                n = sum(
                    len(words[w].forms[f].syllables) for w, f in enumerate(combination)
                )
                misses.append(max(low - n, n - high, 0))
            nearest = combinations[misses.index(min(misses))]
            assert rules.forms_used == nearest
            assert rules.optional_dropped == sum(
                words[w].forms[f].optional_dropped for w, f in enumerate(nearest)
            )
            continue
        fitted += 1
        assert rules.syllable_count == "pass"
        assert rules.alignment == expected.assignments
        assert rules.bends == expected.bends
        assert rules.forms_used == expected.combination
    assert fitted > 100
