"""The shared run around any translator, per section.

ydk:contract:translator/SectionPipeline.
Uses the real scorer and picker directly; never imports a translator implementation.
"""

import time
from collections.abc import Callable, Sequence
from typing import Protocol, TypeVar

from vocalign.errors import EXIT_INVALID_INPUT, VocalignError
from vocalign.picker import Candidate, pick, rank
from vocalign.scorer import LinePhonology, Preset, SoftScoring, count_range, score_draft
from vocalign.softscore.story import StoryCheck
from vocalign.song import Line, Song
from vocalign.translate.log import DraftCounts, LineOutcome, SectionLog, share
from vocalign.translate.repair import reasons, repair_line
from vocalign.translator import (
    DraftBatch,
    Effort,
    LineTarget,
    SectionRequest,
    Translator,
    draft_seed,
)

T = TypeVar("T")


class SectionSoftScorer(SoftScoring, Protocol):
    """A soft scorer whose story result is the StoryCheck the run log keeps."""

    def story(
        self, english_lines: list[str], hebrew_lines: list[str], preset: Preset
    ) -> StoryCheck:
        """Story check of one section."""
        ...


class SectionInvalid(VocalignError):
    """ydk:exception:translator/SectionInvalid: problems are "pointer: message"."""

    def __init__(self, problems: list[str]) -> None:
        """Build the error from its problems."""
        super().__init__(
            "SECTION_INVALID",
            f"{len(problems)} section problem(s)",
            problems,
            EXIT_INVALID_INPUT,
        )


def check_sections(song: Song, section_ids: Sequence[str]) -> None:
    """Raise SectionInvalid listing every unknown or repeated section id."""
    known = {s.id for s in song.sections}
    seen: set[str] = set()
    problems: list[str] = []
    for section_id in section_ids:
        if section_id not in known:
            problems.append(f"{section_id}: not a section id of the song")
        elif section_id in seen:
            problems.append(f"{section_id}: section given more than once")
        seen.add(section_id)
    if problems:
        raise SectionInvalid(problems)


def build_request(song: Song, section_id: str, preset: Preset) -> SectionRequest:
    """Turn a song model section into a SectionRequest.

    ydk:req:translator/section-request.
    """
    check_sections(song, [section_id])
    k = next(i for i, s in enumerate(song.sections) if s.id == section_id)
    section = song.sections[k]
    neighbours = song.sections[max(k - 1, 0) : k] + song.sections[k + 1 : k + 2]
    targets = []
    for line in section.lines:
        low, high = count_range(line.slots)
        targets.append(
            LineTarget(
                line_id=line.id,
                english=line.english,
                syllables=len(line.slots),
                syllables_min=low,
                syllables_max=high,
                rhyme_group=line.rhyme_group,
                kept_text=tuple(kept.hebrew for kept in line.kept_text),
                locked_hebrew=line.locked_hebrew if line.lock != "none" else None,
            )
        )
    return SectionRequest(
        song_title=song.title,
        section_id=section.id,
        section_name=section.name,
        lines=tuple(targets),
        voice=section.voice or song.voice,
        register=song.register,
        context=tuple(line.english for s in neighbours for line in s.lines),
        preset=preset.name,
    )


def run_section(
    song: Song,
    section_id: str,
    translator: Translator,
    soft: SectionSoftScorer,
    phonology: LinePhonology,
    preset: Preset,
    effort: Effort,
    progress: Callable[[str], None] | None = None,
) -> SectionLog:
    """Drafts, scoring, repair, picking and the final story check for one section.

    progress, if given, is called with each phase name as the phase starts.
    """
    request = build_request(song, section_id, preset)
    k = next(i for i, s in enumerate(song.sections) if s.id == section_id)
    section = song.sections[k]
    # Scoring only this section keeps other sections' locked lines out of it.
    alone = song.model_copy(update={"sections": (section,)})
    free = [line.id for line in section.lines if line.lock == "none"]
    seconds: dict[str, float] = {}

    def timed(phase: str, work: Callable[[], T]) -> T:
        if progress is not None:
            progress(phase)
        start = time.perf_counter()
        result = work()
        seconds[phase] = round(time.perf_counter() - start, 3)
        return result

    batch = timed(
        "drafts",
        lambda: (
            translator.write_drafts(
                request, effort.drafts, draft_seed(effort.seed, k, 0)
            )
            if free
            else DraftBatch(drafts=(), requested=0, unusable={})
        ),
    )
    drafted = timed(
        "scoring", lambda: _candidates(alone, batch, preset, phonology, soft)
    )
    passing = {lid: [c for c in drafted[lid] if _passes(c)] for lid in free}
    needing = [lid for lid in free if not passing[lid]]
    position = {line.id: p for p, line in enumerate(section.lines)}
    repaired = timed(
        "repair",
        lambda: {
            lid: repair_line(
                alone,
                lid,
                drafted[lid],
                request,
                translator,
                soft,
                phonology,
                preset,
                effort.seed,
                k,
                position[lid],
                effort.repair_attempts,
                effort.repair_examples,
            )
            for lid in needing
        },
    )
    repairs = {lid: found for lid, (found, _) in repaired.items()}
    attempts = {lid: made for lid, (_, made) in repaired.items()}
    rescued = {lid for lid, found in repairs.items() if any(map(_passes, found))}
    picked = timed(
        "picking",
        lambda: pick(
            song,
            section_id,
            {
                lid: rank(drafted[lid] + repairs.get(lid, []), effort.keep)
                for lid in free
            },
            phonology,
        ),
    )
    story = timed("final", lambda: _final_story(section.lines, picked, soft, preset))
    every = [c for lid in free for c in drafted[lid]]
    good = [c for c in every if _passes(c)]
    return SectionLog(
        section_id=section_id,
        drafts=DraftCounts(
            requested=batch.requested,
            usable=len(batch.drafts),
            unusable=batch.unusable,
        ),
        candidate_lines=len(every),
        passing_lines=len(good),
        pass_share=share(len(good), len(every)),
        unique_candidate_lines=len({(c.line_id, c.hebrew) for c in every}),
        unique_passing_lines=len({(c.line_id, c.hebrew) for c in good}),
        lines=tuple(
            _locked_outcome(line.id)
            if line.lock != "none"
            else LineOutcome(
                line_id=line.id,
                locked=False,
                candidates=len(drafted[line.id]),
                passing=len(passing[line.id]),
                repaired="not_needed"
                if passing[line.id]
                else "rescued"
                if line.id in rescued
                else "not_rescued",
                repair_attempts=attempts.get(line.id, 0),
                picked=picked[line.id],
                flagged=_flagged(picked[line.id]),
                flag_reasons=_flag_reasons(alone, picked[line.id], phonology),
            )
            for line in section.lines
        ),
        repair_tried=len(needing),
        repair_rescued=len(rescued),
        story=story,
        seconds=seconds,
    )


def _candidates(
    song: Song,
    batch: DraftBatch,
    preset: Preset,
    phonology: LinePhonology,
    soft: SoftScoring,
) -> dict[str, list[Candidate]]:
    """Score every usable draft once (one story check each); candidates per line."""
    found: dict[str, list[Candidate]] = {
        line.id: [] for line in song.sections[0].lines if line.lock == "none"
    }
    for tagged in batch.drafts:
        report = score_draft(song, tagged.draft, preset, phonology, soft)
        for score in report.lines:
            if score.source == "draft":
                found[score.line_id].append(
                    Candidate(
                        line_id=score.line_id,
                        hebrew=score.hebrew,
                        source="draft",
                        draft_index=tagged.index,
                        score=score,
                    )
                )
    return found


def _passes(candidate: Candidate) -> bool:
    return candidate.score.status == "pass"


def _locked_outcome(line_id: str) -> LineOutcome:
    return LineOutcome(
        line_id=line_id,
        locked=True,
        candidates=0,
        passing=0,
        repaired="not_needed",
        repair_attempts=0,
        flagged=False,
        flag_reasons=(),
    )


def _flagged(chosen: Candidate | None) -> bool:
    """Flag a line that has no candidate or whose delivered line breaks a hard rule."""
    return chosen is None or not _passes(chosen)


def _flag_reasons(
    song: Song, chosen: Candidate | None, phonology: LinePhonology
) -> tuple[str, ...]:
    """ydk:req:translator/flagged-delivery: the repair note's sentences."""
    if chosen is None:
        return ("no_candidate",)
    return () if _passes(chosen) else reasons(song, chosen.score, phonology)


def _final_story(
    lines: Sequence[Line],
    picked: dict[str, Candidate | None],
    soft: SectionSoftScorer,
    preset: Preset,
) -> StoryCheck | None:
    """Story check of the picked section: locked Hebrew and picked lines, in order."""
    english: list[str] = []
    hebrew: list[str] = []
    for line in lines:
        chosen = picked.get(line.id)
        if line.lock != "none":
            text = line.locked_hebrew
        else:
            text = None if chosen is None else chosen.hebrew
        if text:
            english.append(line.english)
            hebrew.append(text)
    return soft.story(english, hebrew, preset) if hebrew else None
