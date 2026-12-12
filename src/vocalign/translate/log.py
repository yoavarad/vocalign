"""Run log entities (ydk:entity:translator/SectionLog, LineOutcome, RunLog)."""

from collections.abc import Mapping, Sequence
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from vocalign.picker import Candidate
from vocalign.scorer import Preset
from vocalign.softscore.story import StoryCheck
from vocalign.translator import Effort


class _Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class DraftCounts(_Frozen):
    """SectionLog.drafts: requested, usable, and unusable count per reason."""

    requested: int = Field(ge=0)
    usable: int = Field(ge=0)
    unusable: Mapping[str, int]


class LineOutcome(_Frozen):
    """ydk:entity:translator/LineOutcome."""

    line_id: str
    locked: bool
    candidates: int = Field(ge=0)
    passing: int = Field(ge=0)
    repaired: Literal["not_needed", "rescued", "not_rescued"]
    repair_attempts: int = Field(ge=0, le=10)
    picked: Candidate | None = None
    flagged: bool
    flag_reasons: tuple[str, ...]


class SectionLog(_Frozen):
    """ydk:entity:translator/SectionLog."""

    section_id: str
    drafts: DraftCounts
    candidate_lines: int = Field(ge=0)
    passing_lines: int = Field(ge=0)
    pass_share: float = Field(ge=0, le=1)
    unique_candidate_lines: int = Field(ge=0)
    unique_passing_lines: int = Field(ge=0)
    lines: tuple[LineOutcome, ...]
    repair_tried: int = Field(ge=0)
    repair_rescued: int = Field(ge=0)
    # None when the section has no Hebrew line at all.
    story: StoryCheck | None
    seconds: Mapping[str, float]


class RunLog(_Frozen):
    """ydk:entity:translator/RunLog."""

    format_version: Literal[1] = 1
    run_id: str = Field(pattern=r"^\d{8}T\d{6}Z$")
    vocalign_version: str
    song_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    translator: str
    model: Mapping[str, Any]
    preset: Preset
    effort: Effort
    sections: tuple[SectionLog, ...]
    pass_share: float = Field(ge=0, le=1)
    seconds: float = Field(ge=0)


def share(passing: int, candidates: int) -> float:
    """passing / candidates rounded to 4 places; 0 when there are no candidates."""
    return round(passing / candidates, 4) if candidates else 0.0


def run_pass_share(sections: Sequence[SectionLog]) -> float:
    """All sections' passing lines over their candidate lines."""
    return share(
        sum(s.passing_lines for s in sections),
        sum(s.candidate_lines for s in sections),
    )
