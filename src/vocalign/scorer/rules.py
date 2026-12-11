"""Phrase-boundary and stress rules, and the cost-aware alignment search.

ydk:req:scorer/phrase-boundary; ydk:req:scorer/stress-clash;
ydk:req:scorer/syllable-count rules 4 and 5.

The search never lists every fit (fits grow exponentially with granted bends):
per combination it runs a memoised left-to-right search over slots whose state
holds just enough about the open word to add crossing and clash costs exactly.
"""

from collections.abc import Sequence
from functools import cache
from typing import Literal, NamedTuple

from pydantic import BaseModel, ConfigDict

from vocalign.phonology import WordSounds
from vocalign.scorer.alignment import (
    _RANK,
    _SIZE,
    AppliedBend,
    Fit,
    Main,
    SlotAssignment,
    Step,
    _following,
    _materialize,
    _options,
    _suffix_ranges,
    count_delta,
    count_range,
    syllable_count,
)
from vocalign.scorer.forms import Combination
from vocalign.scorer.preset import Preset
from vocalign.song.model import Line, Slot
from vocalign.song.validity import STRESS

_STRONG = _RANK["strong"]
_NORMAL = _RANK["normal"]
_WEAK = _RANK["weak"]


class StressClash(BaseModel):
    """ydk:entity:scorer/StressClash: an unstressed syllable on a stronger slot."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    word_index: int
    word: str
    stressed_slot: int
    clashing_slot: int
    clashing_strength: Literal["strong", "normal"]
    outcome: Literal["fail", "penalty"]


class LineRules(NamedTuple):
    """One line's hard-rule results and the chosen alignment."""

    syllable_count: Literal["pass", "fail"]
    count_delta: int
    phrase_boundary: Literal["pass", "fail", "not_evaluated"]
    crossing_words: tuple[int, ...]
    stress: Literal["pass", "fail", "not_evaluated"]
    clashes: tuple[StressClash, ...]
    alignment: tuple[SlotAssignment, ...]
    bends: tuple[AppliedBend, ...]
    forms_used: Combination
    optional_dropped: int
    soft_penalty: float


def evaluate(
    line: Line, words: Sequence[WordSounds], fit: Fit
) -> tuple[tuple[int, ...], tuple[StressClash, ...]]:
    """Crossing word positions (sorted) and stress clashes of one fit."""
    boundaries = [b for b, s in enumerate(line.slots) if b > 0 and s.phrase_start]
    placed: dict[int, list[SlotAssignment]] = {}
    for assignment in fit.assignments:
        if assignment.word_index is not None:
            placed.setdefault(assignment.word_index, []).append(assignment)
    crossing: list[int] = []
    clashes: list[StressClash] = []
    for w, sung in sorted(placed.items()):
        first, last = sung[0].slot_index, sung[-1].slot_index
        if any(first < b <= last for b in boundaries):
            crossing.append(w)
        syllables = words[w].forms[fit.combination[w]].syllables
        stressed = next(a for a, s in zip(sung, syllables, strict=True) if s.stressed)
        for assignment, syllable in zip(sung, syllables, strict=True):
            strength = assignment.strength
            if (
                syllable.stressed
                or syllable.prefix
                or strength == "weak"
                or _RANK[strength] <= _RANK[stressed.strength]
            ):
                continue
            clashes.append(
                StressClash(
                    word_index=w,
                    word=words[w].written,
                    stressed_slot=stressed.slot_index,
                    clashing_slot=assignment.slot_index,
                    clashing_strength=strength,
                    outcome="fail" if strength == "strong" else "penalty",
                )
            )
    return tuple(crossing), tuple(clashes)


# Open word: (crossed, stressed rank or None, pending normal, pending strong).
_Open = tuple[bool, int | None, int, int]
_Cost = tuple[int, int, float, tuple[int, ...]]
_FRESH: _Open = (False, None, 0, 0)
# Rule 4 order: crossings, strong clashes, soft penalty, dropped, bend positions.
_Key = tuple[int, int, float, int, tuple[int, ...]]


def _best_shape(
    slots: Sequence[Slot],
    options: list[list[tuple[bool, Main]]],
    lo: list[int],
    hi: list[int],
    words: Sequence[WordSounds],
    combination: Combination,
    preset: Preset,
) -> tuple[_Cost, tuple[Step, ...]] | None:
    """Cheapest placement of one combination, or None when its count misses."""
    syllables = [
        (w, s.stressed, s.prefix)
        for w, word in enumerate(words)
        for s in word.forms[combination[w]].syllables
    ]
    total = len(syllables)
    if not lo[0] <= total <= hi[0]:
        return None
    rank = [_RANK[s.strength] for s in slots]

    def place(k: int, sung: int, state: _Open) -> tuple[_Open, int, int]:
        """Sing syllable k at strength `sung`; return state and clash counts."""
        crossed, stressed_rank, pending_normal, pending_strong = state
        _, is_stressed, prefix = syllables[k]
        strong = normal = 0
        if is_stressed:
            strong = pending_strong if sung < _STRONG else 0
            normal = pending_normal if sung == _WEAK else 0
            state = (crossed, sung, 0, 0)
        elif not prefix and sung > _WEAK:
            if stressed_rank is None:
                state = (
                    crossed,
                    None,
                    pending_normal + (sung == _NORMAL),
                    pending_strong + (sung == _STRONG),
                )
            elif sung > stressed_rank:
                strong, normal = (1, 0) if sung == _STRONG else (0, 1)
        return state, strong, normal

    def continues(k: int) -> bool:
        return 0 < k < total and syllables[k - 1][0] == syllables[k][0]

    @cache
    def best(i: int, k: int, state: _Open) -> tuple[_Cost, Step, _Open] | None:
        if i >= len(slots):
            return None
        crossings = 0
        if i > 0 and slots[i].phrase_start and continues(k) and not state[0]:
            crossings, state = 1, (True, *state[1:])
        found: tuple[_Cost, Step, _Open] | None = None
        for add, main in options[i]:
            j = _following(i, main)
            rest = total - k - add - _SIZE[main]
            if not lo[j] <= rest <= hi[j]:
                continue
            sung: list[int] = [_WEAK] if add else []
            if main == "plain":
                sung.append(rank[i])
            elif main == "split":
                sung += [rank[i], _WEAK]
            elif main == "merge_next":
                # Never into a phrase_start slot: song validity rejects that.
                sung.append(max(rank[i], rank[i + 1]))
            strong = normal = 0
            here, n = state, k
            for strength in sung:
                if not continues(n):
                    here = _FRESH
                here, s, m = place(n, strength, here)
                strong, normal, n = strong + s, normal + m, n + 1
            if not continues(n):
                here = _FRESH
            positions = ((i,) if add else ()) + ((i,) if main != "plain" else ())
            soft = preset.normal_clash_penalty * normal
            soft += preset.bend_penalty["pickup_add"] * add
            if main != "plain":
                soft += preset.bend_penalty[main]
            if j >= len(slots):
                suffix: _Cost = (0, 0, 0.0, ())
            else:
                after = best(j, n, here)
                if after is None:
                    continue
                suffix = after[0]
            cost: _Cost = (
                crossings + suffix[0],
                strong + suffix[1],
                _rounded(soft + suffix[2]),
                positions + suffix[3],
            )
            if found is None or cost < found[0]:
                found = (cost, (i, add, main), here)
        return found

    first = best(0, 0, _FRESH)
    if first is None:
        return None
    shape: list[Step] = []
    i, k, state, found = 0, 0, _FRESH, first
    while True:
        step = found[1]
        shape.append(step)
        _, add, main = step
        i, k, state = _following(i, main), k + add + _SIZE[main], found[2]
        if i >= len(slots):
            return first[0], tuple(shape)
        following = best(i, k, state)
        assert following is not None
        found = following


def check_line(
    line: Line,
    words: Sequence[WordSounds],
    combinations: Sequence[Combination],
    preset: Preset,
) -> LineRules:
    """Choose the best fit by ydk:req:scorer/syllable-count rule 4 and judge it."""
    slots = line.slots
    options = [_options(slots, i) for i in range(len(slots))]
    lo, hi = _suffix_ranges(options)
    chosen: tuple[_Key, Combination, tuple[Step, ...]] | None = None
    for combination in combinations:
        result = _best_shape(slots, options, lo, hi, words, combination, preset)
        if result is None:
            continue
        (crossings, strong, soft, positions), shape = result
        dropped = _dropped(words, combination)
        key: _Key = (crossings, strong, soft, dropped, positions)
        if chosen is None or key < chosen[0]:
            chosen = (key, combination, shape)
    if chosen is None:
        delta = count_delta(line, words, combinations)
        low, high = count_range(slots)
        nearest = min(
            combinations,
            key=lambda c: abs(_miss(syllable_count(words, c), low, high)),
        )
        return LineRules(
            syllable_count="fail",
            count_delta=delta,
            phrase_boundary="not_evaluated",
            crossing_words=(),
            stress="not_evaluated",
            clashes=(),
            alignment=(),
            bends=(),
            forms_used=nearest,
            optional_dropped=_dropped(words, nearest),
            soft_penalty=0.0,
        )
    _, combination, shape = chosen
    syllables = [
        (w, STRESS + s.phonemes if s.stressed else s.phonemes)
        for w, word in enumerate(words)
        for s in word.forms[combination[w]].syllables
    ]
    assignments, bends = _materialize(slots, syllables, shape, preset)
    fit = Fit(combination, assignments, bends)
    crossing, clashes = evaluate(line, words, fit)
    normal = sum(clash.outcome == "penalty" for clash in clashes)
    return LineRules(
        syllable_count="pass",
        count_delta=0,
        phrase_boundary="fail" if crossing else "pass",
        crossing_words=crossing,
        stress="fail" if any(c.outcome == "fail" for c in clashes) else "pass",
        clashes=clashes,
        alignment=assignments,
        bends=bends,
        forms_used=combination,
        optional_dropped=_dropped(words, combination),
        soft_penalty=_rounded(
            sum(bend.penalty for bend in bends) + preset.normal_clash_penalty * normal
        ),
    )


def _dropped(words: Sequence[WordSounds], combination: Combination) -> int:
    return sum(words[w].forms[f].optional_dropped for w, f in enumerate(combination))


def _miss(count: int, low: int, high: int) -> int:
    return count - high if count > high else count - low if count < low else 0


def _rounded(penalty: float) -> float:
    """Soft penalty as compared and reported: summation order cannot split a tie."""
    return round(penalty, 9)
