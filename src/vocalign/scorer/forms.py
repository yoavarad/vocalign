"""Word-form combinations in search order (ydk:req:scorer/syllable-count rule 1)."""

import heapq
from collections.abc import Sequence
from typing import NamedTuple

from vocalign.phonology import WordSounds

Combination = tuple[int, ...]


class FormSearch(NamedTuple):
    """Combinations to try, each one form index per word, and whether more remained."""

    combinations: list[Combination]
    truncated: bool


def enumerate_form_combinations(words: Sequence[WordSounds], limit: int) -> FormSearch:
    """Return up to `limit` combinations, one form index per word, in try order.

    Order: fewest optional syllables dropped in total (so the all-fullest
    combination first, since optional_dropped counts from each word's fullest
    form); then drops on earlier words first; then form list order.
    `truncated` is True when combinations remain beyond the limit. Words must be
    readable (a word with no forms yields no combinations).

    Best-first search over each word's forms ranked by syllables dropped, so the
    full product is never built.
    """
    if limit < 1:
        raise ValueError(f"limit must be at least 1, got {limit}")
    ranked = [
        sorted(
            range(len(word.forms)), key=lambda i, w=word: w.forms[i].optional_dropped
        )
        for word in words
    ]
    dropped = [
        [words[w].forms[i].optional_dropped for i in order]
        for w, order in enumerate(ranked)
    ]
    if any(not order for order in ranked):
        return FormSearch([], False)

    def key(ranks: Combination) -> tuple[int, tuple[int, ...], Combination]:
        drops = tuple(dropped[w][r] for w, r in enumerate(ranks))
        return (
            sum(drops),
            tuple(-d for d in drops),
            tuple(ranked[w][r] for w, r in enumerate(ranks)),
        )

    start: Combination = (0,) * len(words)
    heap = [(key(start), start)]
    seen = {start}
    combinations: list[Combination] = []
    while heap:
        if len(combinations) == limit:
            return FormSearch(combinations, True)
        _, ranks = heapq.heappop(heap)
        combinations.append(tuple(ranked[w][r] for w, r in enumerate(ranks)))
        for w in range(len(ranks)):
            if ranks[w] + 1 < len(ranked[w]):
                following = (*ranks[:w], ranks[w] + 1, *ranks[w + 1 :])
                if following not in seen:
                    seen.add(following)
                    heapq.heappush(heap, (key(following), following))
    return FormSearch(combinations, False)
