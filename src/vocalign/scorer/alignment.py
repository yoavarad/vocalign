"""Place a line's syllables on its slots using granted bends.

ydk:req:scorer/syllable-count rules 2, 3 and 5; ydk:req:song/bend-kinds;
ydk:req:scorer/bend-penalty.
"""

from collections.abc import Iterator, Sequence
from typing import Literal, NamedTuple

from pydantic import BaseModel, ConfigDict, Field, NonNegativeFloat

from vocalign.phonology import WordSounds
from vocalign.scorer.forms import Combination
from vocalign.scorer.preset import Preset
from vocalign.song.model import BendKind, Line, Slot, Strength
from vocalign.song.validity import STRESS

AssignmentKind = Literal[
    "normal", "split_first", "split_second", "merged", "pickup_added", "dropped"
]
Main = Literal["plain", "split", "merge_next", "pickup_drop"]
Option = tuple[bool, Main]
Step = tuple[int, bool, Main]

_MAIN_BENDS: tuple[Main, ...] = ("split", "merge_next", "pickup_drop")
_SIZE: dict[Main, int] = {"plain": 1, "split": 2, "merge_next": 1, "pickup_drop": 0}
_RANK: dict[Strength, int] = {"weak": 0, "normal": 1, "strong": 2}


class SlotAssignment(BaseModel):
    """ydk:entity:scorer/SlotAssignment: what one slot sings in a fit."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    slot_index: int = Field(ge=0)
    kind: AssignmentKind
    word_index: int | None = None
    syllable: str | None = None
    strength: Strength


class AppliedBend(BaseModel):
    """ydk:entity:scorer/AppliedBend: one granted bend a fit uses."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: BendKind
    slot_index: int = Field(ge=0)
    penalty: NonNegativeFloat


class Fit(NamedTuple):
    """One exact placement: every syllable and every slot used."""

    combination: Combination
    assignments: tuple[SlotAssignment, ...]
    bends: tuple[AppliedBend, ...]


def _options(slots: Sequence[Slot], i: int) -> list[Option]:
    bends = slots[i].bends
    adds = (False, True) if "pickup_add" in bends else (False,)
    mains: list[Main] = ["plain"]
    mains += [
        main
        for main in _MAIN_BENDS
        if main in bends and (main != "merge_next" or i + 1 < len(slots))
    ]
    return [(add, main) for add in adds for main in mains]


def _following(i: int, main: Main) -> int:
    return i + 2 if main == "merge_next" else i + 1


def _suffix_ranges(options: list[list[Option]]) -> tuple[list[int], list[int]]:
    """Fewest and most syllables placeable from each slot position to the end."""
    lo = [0] * (len(options) + 2)
    hi = [0] * (len(options) + 2)
    for i in range(len(options) - 1, -1, -1):
        sized = [(add + _SIZE[main], _following(i, main)) for add, main in options[i]]
        lo[i] = min(size + lo[j] for size, j in sized)
        hi[i] = max(size + hi[j] for size, j in sized)
    return lo, hi


def count_range(slots: Sequence[Slot]) -> tuple[int, int]:
    """Lowest and highest syllable count the slots take with granted bends only.

    Every count in between is reachable too.
    """
    lo, hi = _suffix_ranges([_options(slots, i) for i in range(len(slots))])
    return lo[0], hi[0]


def syllable_count(words: Sequence[WordSounds], combination: Combination) -> int:
    """Syllables in the chosen form of every word."""
    return sum(
        len(word.forms[combination[w]].syllables) for w, word in enumerate(words)
    )


def count_delta(
    line: Line, words: Sequence[WordSounds], combinations: Sequence[Combination]
) -> int:
    """0 when some combination fits the count; else the smallest signed miss.

    Ties go to the earlier combination (ydk:req:scorer/syllable-count rule 5).
    """
    if not combinations:
        raise ValueError("count_delta needs at least one combination")
    lo, hi = count_range(line.slots)
    deltas = []
    for combination in combinations:
        n = syllable_count(words, combination)
        deltas.append(n - hi if n > hi else n - lo if n < lo else 0)
    return min(deltas, key=abs)


def _shapes(
    options: list[list[Option]], total: int, lo: list[int], hi: list[int]
) -> Iterator[tuple[Step, ...]]:
    path: list[Step] = []

    def walk(i: int, left: int) -> Iterator[tuple[Step, ...]]:
        if i >= len(options):
            yield tuple(path)
            return
        for add, main in options[i]:
            j = _following(i, main)
            rest = left - add - _SIZE[main]
            if lo[j] <= rest <= hi[j]:
                path.append((i, add, main))
                yield from walk(j, rest)
                path.pop()

    if lo[0] <= total <= hi[0]:
        yield from walk(0, total)


def _materialize(
    slots: Sequence[Slot],
    syllables: list[tuple[int, str]],
    shape: tuple[Step, ...],
    preset: Preset,
) -> tuple[tuple[SlotAssignment, ...], tuple[AppliedBend, ...]]:
    assignments: list[SlotAssignment] = []
    bends: list[AppliedBend] = []
    k = 0
    for i, add, main in shape:
        strength = slots[i].strength
        parts: list[tuple[AssignmentKind, Strength]] = []
        if add:
            parts.append(("pickup_added", "weak"))
            bends.append(
                AppliedBend(
                    kind="pickup_add",
                    slot_index=i,
                    penalty=preset.bend_penalty["pickup_add"],
                )
            )
        if main == "plain":
            parts.append(("normal", strength))
        elif main == "split":
            parts += [("split_first", strength), ("split_second", "weak")]
        elif main == "merge_next":
            stronger = max(strength, slots[i + 1].strength, key=_RANK.__getitem__)
            parts.append(("merged", stronger))
        for kind, sung in parts:
            word_index, text = syllables[k]
            k += 1
            assignments.append(
                SlotAssignment(
                    slot_index=i,
                    kind=kind,
                    word_index=word_index,
                    syllable=text,
                    strength=sung,
                )
            )
        if main == "pickup_drop":
            assignments.append(
                SlotAssignment(slot_index=i, kind="dropped", strength=strength)
            )
        if main != "plain":
            bends.append(
                AppliedBend(kind=main, slot_index=i, penalty=preset.bend_penalty[main])
            )
    return tuple(assignments), tuple(bends)


def iter_fits(
    line: Line,
    words: Sequence[WordSounds],
    combinations: Sequence[Combination],
    preset: Preset,
) -> Iterator[Fit]:
    """Lazily yield every exact fit, by combination order then placement order.

    Placement order: no pickup_add before pickup_add; plain, split, merge_next,
    pickup_drop. A bend is used only where the slot grants it.
    """
    slots = line.slots
    options = [_options(slots, i) for i in range(len(slots))]
    lo, hi = _suffix_ranges(options)
    for combination in combinations:
        syllables = [
            (w, STRESS + s.phonemes if s.stressed else s.phonemes)
            for w, word in enumerate(words)
            for s in word.forms[combination[w]].syllables
        ]
        for shape in _shapes(options, len(syllables), lo, hi):
            assignments, bends = _materialize(slots, syllables, shape, preset)
            yield Fit(combination, assignments, bends)
