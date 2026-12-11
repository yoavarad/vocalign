"""Whole-draft scoring and the score report (ydk:contract:scorer/Scorer score_draft).

ydk:entity:scorer/ScoreReport; report-level warnings per ydk:req:song/override-scope
and ydk:req:scorer/dropped-rhyme. No timestamps: the same inputs give the same JSON.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from vocalign.phonology import ToolName
from vocalign.scorer.line import (
    LineAnalysis,
    LinePhonology,
    LineScore,
    SoftScoring,
    analyse_draft,
)
from vocalign.scorer.preset import Preset
from vocalign.scorer.rhyme import RhymeGroupScore, score_rhyme_groups
from vocalign.scorer.warning import ScoreWarning
from vocalign.song import Draft, PronunciationOverride, Song

_STATUSES = ("pass", "fail", "unreadable", "accepted_locked")


class ScoreReport(BaseModel):
    """ydk:entity:scorer/ScoreReport: the result of scoring one draft."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_version: Literal[1] = 1
    song_title: str
    preset: str
    tool: ToolName
    lines: tuple[LineScore, ...]
    rhyme_groups: tuple[RhymeGroupScore, ...]
    soft_penalty_total: float
    counts: dict[str, int]
    warnings: tuple[ScoreWarning, ...]


def score_draft(
    song: Song,
    draft: Draft,
    preset: Preset,
    phonology: LinePhonology,
    soft_scorer: SoftScoring | None = None,
) -> ScoreReport:
    """Score every draft and locked line, grade rhyme groups, total the penalties.

    A soft scorer fills the story and naturalness values; without one the report is
    exactly step 1's.
    """
    analyses = analyse_draft(song, draft, preset, phonology, soft_scorer)
    groups, warnings = score_rhyme_groups(
        song, {a.score.line_id: a.ending for a in analyses}, preset
    )
    warnings += [
        _unused(override)
        for override in song.pronunciation_overrides
        if not any(_matches(override, a) for a in analyses)
    ]
    lines = tuple(a.score for a in analyses)
    # Nothing scored: an empty line names the tool without a tool call.
    tool = analyses[0].tool if analyses else phonology.analyze_line("").tool
    total = sum(line.soft_penalty for line in lines) + sum(g.penalty for g in groups)
    return ScoreReport(
        song_title=song.title,
        preset=preset.name,
        tool=tool,
        lines=lines,
        rhyme_groups=tuple(groups),
        soft_penalty_total=round(total, 9),
        counts={s: sum(line.status == s for line in lines) for s in _STATUSES},
        warnings=tuple(warnings),
    )


def report_json(report: ScoreReport) -> str:
    """Serialize the report: 2-space indent, Hebrew unescaped, field order, newline."""
    return report.model_dump_json(indent=2) + "\n"


def _matches(override: PronunciationOverride, analysis: LineAnalysis) -> bool:
    """Tell whether the override's word is in the line and its scope covers it."""
    in_scope = override.line_id in (None, analysis.score.line_id)
    return in_scope and override.word in analysis.words


def _unused(override: PronunciationOverride) -> ScoreWarning:
    scope = "" if override.line_id is None else f" for line {override.line_id}"
    return ScoreWarning(
        code="override_unused",
        message=f"The pronunciation override for '{override.word}'{scope} matches "
        "no word in any scored line.",
    )
