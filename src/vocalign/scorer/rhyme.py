"""Rhyme grades and rhyme group scores.

Implements ydk:req:scorer/rhyme-grade and ydk:req:scorer/dropped-rhyme.
"""

import itertools
from collections.abc import Mapping

from pydantic import BaseModel, ConfigDict, NonNegativeFloat

from vocalign.phonology import RhymeSound
from vocalign.scorer.preset import Preset, RhymeGrade
from vocalign.scorer.warning import ScoreWarning
from vocalign.song import Song

# Sound classes: these pairs count as the same sound (ydk:req:scorer/rhyme-grade).
_SOUND_CLASSES = str.maketrans({"x": chr(0x03C7), "r": chr(0x0281), "g": chr(0x0261)})
_GRADE_ORDER: tuple[RhymeGrade, ...] = ("none", "weak", "plain", "rich")


class RhymeGroupScore(BaseModel):
    """ydk:entity:scorer/RhymeGroupScore: grade of one English rhyme group."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    section_id: str
    group: str
    line_ids: list[str]
    pair_grades: list[RhymeGrade]
    grade: RhymeGrade
    dropped: bool
    penalty: NonNegativeFloat


def _same(a: str, b: str) -> bool:
    return a.translate(_SOUND_CLASSES) == b.translate(_SOUND_CLASSES)


def _step_back(sound: RhymeSound) -> str:
    """The sound one step before the plain match: onset, or previous vowel if open."""
    return sound.previous_vowel if sound.open else sound.onset


def grade_rhyme(a: RhymeSound, b: RhymeSound) -> RhymeGrade:
    """Grade two line endings by sound (ydk:req:scorer/rhyme-grade)."""
    tails_match = _same(a.tail, b.tail)
    plain = tails_match and (not a.open or _same(a.onset, b.onset))
    reaches_back = bool(_step_back(a)) and _same(_step_back(a), _step_back(b))
    if a.suffix is not None and a.suffix == b.suffix:
        if not tails_match:
            return "weak"
        # A suffix value is also its sound; weak when the plain match lies inside it.
        matched = (a.onset + a.tail) if a.open else a.tail
        inside = a.suffix.endswith(matched.translate(_SOUND_CLASSES))
        if plain and inside and not reaches_back:
            return "weak"
    if not plain:
        return "none"
    return "rich" if reaches_back else "plain"


def score_rhyme_groups(
    song: Song, endings: Mapping[str, RhymeSound | None], preset: Preset
) -> tuple[list[RhymeGroupScore], list[ScoreWarning]]:
    """Grade the song's rhyme groups (ydk:req:scorer/dropped-rhyme).

    `endings` maps each scored line id to the rhyme sound of its last word, or
    None when the line is unreadable. Lines missing from `endings` are not in the
    draft and are left out silently. Returns one score per group with at least
    two graded lines, in song order, and the rhyme_line_unreadable and
    dropped_rhyme warnings.
    """
    scores: list[RhymeGroupScore] = []
    warnings: list[ScoreWarning] = []
    minimum = _GRADE_ORDER.index(preset.min_rhyme_grade)
    for section in song.sections:
        groups: dict[str, list[str]] = {}
        for line in section.lines:
            if line.rhyme_group is not None and line.id in endings:
                groups.setdefault(line.rhyme_group, []).append(line.id)
        for label, line_ids in groups.items():
            graded: list[tuple[str, RhymeSound]] = []
            for line_id in line_ids:
                ending = endings[line_id]
                if ending is None:
                    warnings.append(
                        ScoreWarning(
                            code="rhyme_line_unreadable",
                            line_id=line_id,
                            message=f"Line {line_id} could not be read, so rhyme "
                            f"group {label} is graded without it.",
                        )
                    )
                else:
                    graded.append((line_id, ending))
            if len(graded) < 2:
                continue
            pair_grades = [
                grade_rhyme(a, b)
                for (_, a), (_, b) in itertools.combinations(graded, 2)
            ]
            grade = min(pair_grades, key=_GRADE_ORDER.index)
            dropped = _GRADE_ORDER.index(grade) < minimum
            if dropped:
                warnings.append(
                    ScoreWarning(
                        code="dropped_rhyme",
                        message=f"Rhyme group {label} in section {section.id} is "
                        f"graded {grade}, below {preset.min_rhyme_grade}, so the "
                        "rhyme is dropped.",
                    )
                )
            scores.append(
                RhymeGroupScore(
                    section_id=section.id,
                    group=label,
                    line_ids=[line_id for line_id, _ in graded],
                    pair_grades=pair_grades,
                    grade=grade,
                    dropped=dropped,
                    penalty=preset.rhyme_penalty[grade],
                )
            )
    return scores, warnings
