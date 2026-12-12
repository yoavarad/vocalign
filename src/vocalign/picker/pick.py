"""Choose one candidate per line, best total per rhyme group.

Implements ydk:req:picker/top-candidates (options) and
ydk:req:picker/rhyme-combination.
"""

import itertools
from collections.abc import Callable, Mapping, Sequence

from vocalign.phonology import RhymeSound
from vocalign.picker.candidate import Candidate
from vocalign.scorer import grade_rhyme
from vocalign.scorer.line import LinePhonology
from vocalign.scorer.preset import RhymeGrade
from vocalign.song import Line, Song

_MIN_RHYME_LINES = 2
_GRADES: tuple[RhymeGrade, ...] = ("none", "weak", "plain", "rich")
GradeRhyme = Callable[[RhymeSound, RhymeSound], RhymeGrade]


def _options(ranked: Sequence[Candidate]) -> list[Candidate]:
    """Return the passing candidates when any pass, else only the least-bad one."""
    passing = [c for c in ranked if c.score.status == "pass"]
    return passing or list(ranked[:1])


def _ending(
    phonology: LinePhonology, song: Song, line_id: str, hebrew: str
) -> RhymeSound | None:
    words = phonology.analyze_line(hebrew, song.pronunciation_overrides, line_id).words
    return words[-1].rhyme_sound if words else None


def _group_grade(endings: Sequence[RhymeSound | None], grade: GradeRhyme) -> int:
    """Lowest pairwise grade as an index; an unreadable ending grades none."""
    lowest = len(_GRADES) - 1
    for a, b in itertools.combinations(endings, 2):
        pair = 0 if a is None or b is None else _GRADES.index(grade(a, b))
        lowest = min(lowest, pair)
    return lowest


def _sum_keys(combo: Sequence[Candidate]) -> tuple[float, ...]:
    keys = [c.score.rank_key for c in combo]
    return tuple(sum(column) for column in zip(*keys, strict=True))


def pick(
    song: Song,
    section_id: str,
    ranked: Mapping[str, Sequence[Candidate]],
    phonology: LinePhonology,
    grade: GradeRhyme = grade_rhyme,
) -> dict[str, Candidate | None]:
    """Pick one candidate per non-locked line of the section; None when it has none.

    `ranked` holds each line's output of `rank` (best first). Locked lines get no
    entry: their locked Hebrew only anchors the rhyme of their group. An unreadable
    ending grades none. A group tries every combination, 5 to the power of its size.
    """
    section = next(s for s in song.sections if s.id == section_id)
    options = {
        line.id: _options(ranked.get(line.id, ()))
        for line in section.lines
        if line.lock == "none"
    }
    chosen: dict[str, Candidate | None] = {
        line_id: (opts[0] if opts else None) for line_id, opts in options.items()
    }
    groups: dict[str, list[Line]] = {}
    for line in section.lines:
        if line.rhyme_group is not None:
            groups.setdefault(line.rhyme_group, []).append(line)
    for lines in groups.values():
        chosen.update(_pick_group(song, lines, options, phonology, grade))
    return chosen


def _pick_group(
    song: Song,
    lines: Sequence[Line],
    options: Mapping[str, Sequence[Candidate]],
    phonology: LinePhonology,
    grade: GradeRhyme,
) -> dict[str, Candidate | None]:
    free = [line for line in lines if line.lock == "none" and options[line.id]]
    anchors = [
        _ending(phonology, song, line.id, line.locked_hebrew)
        for line in lines
        if line.lock != "none" and line.locked_hebrew
    ]
    if len(free) + len(anchors) < _MIN_RHYME_LINES or not free:
        return {}
    endings = {
        (line.id, i): _ending(phonology, song, line.id, c.hebrew)
        for line in free
        for i, c in enumerate(options[line.id])
    }
    best: tuple[tuple[int, tuple[float, ...]], tuple[int, ...]] | None = None
    for indexes in itertools.product(*(range(len(options[ln.id])) for ln in free)):
        combo = [options[ln.id][i] for ln, i in zip(free, indexes, strict=True)]
        sounds = anchors + [
            endings[ln.id, i] for ln, i in zip(free, indexes, strict=True)
        ]
        # Higher grade first, then lower summed keys; earlier indexes win ties.
        key = (-_group_grade(sounds, grade), _sum_keys(combo))
        if best is None or key < best[0]:
            best = (key, indexes)
    assert best is not None
    return {ln.id: options[ln.id][i] for ln, i in zip(free, best[1], strict=True)}
