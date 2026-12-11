"""Per-line analysis: one LineScore per draft or locked line.

ydk:entity:scorer/LineScore; ydk:req:scorer/locked-lines; ydk:req:scorer/kept-text;
ydk:req:scorer/failure-order; ydk:req:scorer/deferred-soft-scores;
ydk:req:phonology/unreadable-word. Line-level warnings are built here; report
assembly (vocalign.scorer.report) uses the other facts recorded on LineAnalysis.
"""

import re
from collections.abc import Sequence
from typing import Literal, NamedTuple, Protocol

from pydantic import BaseModel, ConfigDict

from vocalign.phonology import LineSounds, RhymeSound, ToolName
from vocalign.phonology.normalize import strip_punctuation
from vocalign.scorer.alignment import AppliedBend, SlotAssignment
from vocalign.scorer.forms import enumerate_form_combinations
from vocalign.scorer.preset import Preset
from vocalign.scorer.rules import StressClash, check_line
from vocalign.scorer.warning import ScoreWarning
from vocalign.song import (
    Draft,
    DraftInvalid,
    Line,
    Problem,
    PronunciationOverride,
    Song,
)

RuleResult = Literal["pass", "fail", "not_evaluated"]
NotScored = Literal["not_scored"]
RankKey = tuple[int, int, int, float]
Source = Literal["draft", "locked_candidate", "locked_hand_written"]

UNREADABLE_RANK = 1000
DEFERRED = ("story", "naturalness", "mood", "voice", "register")
_JOINERS = re.compile("[-־]")
_SOURCE: dict[str, Source] = {
    "none": "draft",
    "candidate": "locked_candidate",
    "hand_written": "locked_hand_written",
}


class LineScore(BaseModel):
    """ydk:entity:scorer/LineScore: hard rules, alignment and soft penalty of a line."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    line_id: str
    section_id: str
    hebrew: str
    source: Source
    status: Literal["pass", "fail", "unreadable", "accepted_locked"]
    syllable_count: RuleResult
    count_delta: int | None
    phrase_boundary: RuleResult
    crossing_words: tuple[int, ...]
    stress: RuleResult
    clashes: tuple[StressClash, ...]
    alignment: tuple[SlotAssignment, ...]
    bends: tuple[AppliedBend, ...]
    forms_used: tuple[int, ...]
    soft: dict[str, float | NotScored]
    soft_penalty: float
    rank_key: RankKey
    warnings: tuple[ScoreWarning, ...] = ()


class LineAnalysis(NamedTuple):
    """A LineScore plus the facts report assembly turns into rhyme and warnings."""

    score: LineScore
    ending: RhymeSound | None
    unreadable_words: tuple[tuple[int, str], ...]  # (word position, written word)
    kept_text_missing: tuple[str, ...]
    search_truncated: bool
    tool: ToolName
    words: tuple[str, ...]  # normalized words, for override matching


class LinePhonology(Protocol):
    """The part of vocalign.phonology.Phonology the scorer uses."""

    def analyze_line(
        self,
        text: str,
        overrides: Sequence[PronunciationOverride] = (),
        line_id: str | None = None,
    ) -> LineSounds:
        """Analyse one line; see Phonology.analyze_line."""
        ...


def analyse_line(
    song: Song, line_id: str, hebrew: str, preset: Preset, phonology: LinePhonology
) -> LineAnalysis:
    """Analyse one Hebrew line against its song model line (one phonology call)."""
    section_id, line = _find(song, line_id)
    sounds = phonology.analyze_line(hebrew, song.pronunciation_overrides, line_id)
    words = sounds.words
    source = _SOURCE[line.lock]
    pieces = [
        strip_punctuation(piece)
        for w in words
        for piece in _JOINERS.split(w.written)
        if strip_punctuation(piece)
    ]
    missing = _missing_kept_text(line, pieces)
    unreadable = tuple((i, w.written) for i, w in enumerate(words) if not w.readable)
    normalized = tuple(w.normalized for w in words)
    if unreadable:
        score = LineScore(
            line_id=line_id,
            section_id=section_id,
            hebrew=hebrew,
            source=source,
            status="unreadable",
            syllable_count="not_evaluated",
            count_delta=None,
            phrase_boundary="not_evaluated",
            crossing_words=(),
            stress="not_evaluated",
            clashes=(),
            alignment=(),
            bends=(),
            forms_used=(),
            soft=_soft(0.0, 0.0),
            soft_penalty=0.0,
            rank_key=(UNREADABLE_RANK, 0, 0, 0.0),
            warnings=_warnings(line_id, unreadable, missing, False),
        )
        return LineAnalysis(
            score, None, unreadable, missing, False, sounds.tool, normalized
        )
    search = enumerate_form_combinations(words, preset.max_form_combinations)
    rules = check_line(line, words, search.combinations, preset)
    broken = "fail" in (rules.syllable_count, rules.phrase_boundary, rules.stress)
    if not broken:
        status = "pass"
    elif line.lock == "hand_written":
        status = "accepted_locked"
    else:
        status = "fail"
    bends = sum(bend.penalty for bend in rules.bends)
    strong = sum(clash.outcome == "fail" for clash in rules.clashes)
    score = LineScore(
        line_id=line_id,
        section_id=section_id,
        hebrew=hebrew,
        source=source,
        status=status,
        syllable_count=rules.syllable_count,
        count_delta=rules.count_delta,
        phrase_boundary=rules.phrase_boundary,
        crossing_words=rules.crossing_words,
        stress=rules.stress,
        clashes=rules.clashes,
        alignment=rules.alignment,
        bends=rules.bends,
        forms_used=rules.forms_used,
        soft=_soft(bends, rules.soft_penalty - bends),
        soft_penalty=rules.soft_penalty,
        rank_key=(
            abs(rules.count_delta),
            len(rules.crossing_words),
            strong,
            rules.soft_penalty,
        ),
        warnings=_warnings(line_id, (), missing, search.truncated),
    )
    ending = words[-1].rhyme_sound if words else None
    return LineAnalysis(
        score, ending, (), missing, search.truncated, sounds.tool, normalized
    )


def score_line(
    song: Song, line_id: str, hebrew: str, preset: Preset, phonology: LinePhonology
) -> LineScore:
    """ydk:contract:scorer/Scorer score_line: the LineScore of one Hebrew line."""
    return analyse_line(song, line_id, hebrew, preset, phonology).score


def analyse_draft(
    song: Song, draft: Draft, preset: Preset, phonology: LinePhonology
) -> list[LineAnalysis]:
    """Analyse every draft line and every locked line once, in song order.

    A draft naming a locked line raises DraftInvalid before any line is analysed.
    """
    locked = [
        Problem(
            f"/lines/{line.id}",
            f"line '{line.id}' is locked; its Hebrew comes from the song model.",
        )
        for section in song.sections
        for line in section.lines
        if line.lock != "none" and line.id in draft.lines
    ]
    if locked:
        raise DraftInvalid("draft", locked)
    analyses: list[LineAnalysis] = []
    for section in song.sections:
        for line in section.lines:
            if line.lock != "none" and line.locked_hebrew is not None:
                hebrew = line.locked_hebrew
            elif line.id in draft.lines:
                hebrew = draft.lines[line.id]
            else:
                continue
            analyses.append(analyse_line(song, line.id, hebrew, preset, phonology))
    return analyses


def _find(song: Song, line_id: str) -> tuple[str, Line]:
    for section in song.sections:
        for line in section.lines:
            if line.id == line_id:
                return section.id, line
    raise ValueError(f"no line '{line_id}' in the song")


def _missing_kept_text(line: Line, words: Sequence[str]) -> tuple[str, ...]:
    """Kept texts whose words are not one contiguous run of the line's words."""
    missing: list[str] = []
    for kept in line.kept_text:
        run = kept.hebrew.split()
        if not any(
            list(words[i : i + len(run)]) == run
            for i in range(len(words) - len(run) + 1)
        ):
            missing.append(kept.hebrew)
    return tuple(missing)


def _warnings(
    line_id: str,
    unreadable: Sequence[tuple[int, str]],
    missing: Sequence[str],
    truncated: bool,
) -> tuple[ScoreWarning, ...]:
    """Line-level warnings: unreadable_word, kept_text_missing, search_truncated."""
    warnings = [
        ScoreWarning(
            code="unreadable_word",
            line_id=line_id,
            message=f"Line {line_id}: word {position + 1} ('{written}') could not "
            "be read; add a pronunciation override for it.",
        )
        for position, written in unreadable
    ]
    warnings += [
        ScoreWarning(
            code="kept_text_missing",
            line_id=line_id,
            message=f"Line {line_id} does not contain its kept text '{kept}'.",
        )
        for kept in missing
    ]
    if truncated:
        warnings.append(
            ScoreWarning(
                code="search_truncated",
                line_id=line_id,
                message=f"Line {line_id} has more word-form combinations than the "
                "preset tries; pin word forms with a pronunciation override.",
            )
        )
    return tuple(warnings)


def _soft(bends: float, stress: float) -> dict[str, float | NotScored]:
    """ydk:req:scorer/deferred-soft-scores: two scored keys, five not scored."""
    soft: dict[str, float | NotScored] = {
        "bends": round(bends, 9),
        "stress": round(stress, 9),
    }
    soft.update(dict.fromkeys(DEFERRED, "not_scored"))
    return soft
