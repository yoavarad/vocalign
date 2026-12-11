"""Form-combination order and truncation (ydk:req:scorer/syllable-count, AC1).

Words are fixed WordSounds, as a stub phonology would return them.
"""

import itertools
import random
import time

import pytest

from vocalign.phonology import Syllable, WordForm, WordSounds
from vocalign.scorer import enumerate_form_combinations


def form(syllable_count: int, dropped: int) -> WordForm:
    syllables = [
        Syllable(phonemes="ta", stressed=index == 0, prefix=False)
        for index in range(syllable_count)
    ]
    return WordForm(syllables=syllables, optional_dropped=dropped)


def word(*dropped_per_form: int) -> WordSounds:
    """A readable word; form i leaves out dropped_per_form[i] optional syllables."""
    spoken_count = 4
    return WordSounds(
        written="w",
        normalized="w",
        readable=True,
        forms=[form(spoken_count - dropped, dropped) for dropped in dropped_per_form],
        source="tool",
    )


def test_single_spoken_form_gives_one_combination() -> None:
    search = enumerate_form_combinations([word(0), word(0)], limit=256)
    assert search.combinations == [(0, 0)]
    assert search.truncated is False


def test_spoken_first_then_fewest_dropped_then_left_to_right() -> None:
    search = enumerate_form_combinations([word(0, 1), word(0, 1)], limit=256)
    assert search.combinations == [(0, 0), (1, 0), (0, 1), (1, 1)]
    assert search.truncated is False


def test_order_uses_dropped_counts_not_form_positions() -> None:
    search = enumerate_form_combinations([word(0, 2, 1), word(0, 1)], limit=256)
    assert search.combinations == [
        (0, 0),
        (2, 0),
        (0, 1),
        (1, 0),
        (2, 1),
        (1, 1),
    ]


def test_ties_in_total_dropped_prefer_drops_on_earlier_words() -> None:
    search = enumerate_form_combinations([word(0, 1, 2), word(0, 1)], limit=256)
    assert search.combinations == [
        (0, 0),
        (1, 0),
        (0, 1),
        (2, 0),
        (1, 1),
        (2, 1),
    ]


def test_forms_with_equal_drops_keep_their_list_order() -> None:
    search = enumerate_form_combinations([word(0, 1, 1)], limit=256)
    assert search.combinations == [(0,), (1,), (2,)]


def test_twelve_two_form_words_stop_at_the_limit_with_truncated_flag() -> None:
    words = [word(0, 1) for _ in range(12)]
    search = enumerate_form_combinations(words, limit=256)
    assert len(search.combinations) == 256
    assert search.truncated is True
    assert search.combinations[0] == (0,) * 12
    totals = [sum(combination) for combination in search.combinations]
    assert totals == sorted(totals)
    assert len(set(search.combinations)) == 256


def test_limit_equal_to_all_combinations_is_not_truncated() -> None:
    words = [word(0, 1), word(0, 1)]
    assert enumerate_form_combinations(words, limit=4).truncated is False
    truncated = enumerate_form_combinations(words, limit=3)
    assert truncated.combinations == [(0, 0), (1, 0), (0, 1)]
    assert truncated.truncated is True


def test_no_words_gives_the_empty_combination() -> None:
    search = enumerate_form_combinations([], limit=256)
    assert search.combinations == [()]
    assert search.truncated is False


def test_large_search_space_is_not_fully_enumerated() -> None:
    words = [word(0, 1, 2, 3, 1, 2, 3, 1) for _ in range(12)]
    start = time.perf_counter()
    search = enumerate_form_combinations(words, limit=4096)
    assert time.perf_counter() - start < 2
    assert len(search.combinations) == 4096
    assert search.truncated is True


def _oracle(drops: list[list[int]]) -> list[tuple[int, ...]]:
    """Every combination, sorted by the spec order written out directly."""

    def order(combination: tuple[int, ...]) -> tuple[object, ...]:
        per_word = [drops[w][i] for w, i in enumerate(combination)]
        return (sum(per_word), [-d for d in per_word], combination)

    return sorted(itertools.product(*(range(len(d)) for d in drops)), key=order)


@pytest.mark.parametrize("seed", range(20))
def test_order_matches_brute_force_sort_at_every_limit(seed: int) -> None:
    rng = random.Random(seed)
    drops = [
        [0, *(rng.randint(0, 3) for _ in range(rng.randint(0, 3)))]
        for _ in range(rng.randint(1, 4))
    ]
    expected = _oracle(drops)
    words = [word(*d) for d in drops]
    for limit in {1, 2, len(expected) - 1, len(expected), len(expected) + 1} - {0}:
        search = enumerate_form_combinations(words, limit=limit)
        assert search.combinations == expected[:limit]
        assert search.truncated is (limit < len(expected))


def test_limit_below_one_is_rejected() -> None:
    with pytest.raises(ValueError, match="limit"):
        enumerate_form_combinations([word(0)], limit=0)
