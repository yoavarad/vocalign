"""Translator entities and seed formulas (ydk:entity:translator/*)."""

import warnings
from collections.abc import Mapping
from types import MappingProxyType
from typing import Annotated, Literal

from pydantic import AfterValidator, Field, StrictInt, StrictStr, model_validator

from vocalign.song import Draft, Voice
from vocalign.song.model import _Frozen

UNUSABLE_REASONS = ("wrong_line_count", "latin_letters", "empty_line", "cut_off")


class LineTarget(_Frozen):
    """ydk:entity:translator/LineTarget."""

    line_id: StrictStr
    english: StrictStr
    syllables: StrictInt = Field(ge=0)
    syllables_min: StrictInt = Field(ge=0)
    syllables_max: StrictInt = Field(ge=0)
    rhyme_group: StrictStr | None = None
    kept_text: tuple[StrictStr, ...]
    locked_hebrew: StrictStr | None = None

    @model_validator(mode="after")
    def _min_le_max(self) -> "LineTarget":
        if self.syllables_min > self.syllables_max:
            raise ValueError("syllables_min must not exceed syllables_max")
        return self


class FailingCandidate(_Frozen):
    """One entry of a RepairNote: a failing candidate and why it failed."""

    hebrew: StrictStr
    reasons: tuple[StrictStr, ...]


class RepairNote(_Frozen):
    """ydk:entity:translator/RepairNote: failing is empty with no usable draft."""

    line_id: StrictStr
    failing: Annotated[tuple[FailingCandidate, ...], Field(max_length=3)]


# The spec names the field "register", which shadows a pydantic classmethod.
with warnings.catch_warnings():
    warnings.filterwarnings(
        "ignore", message='Field name "register"', category=UserWarning
    )

    class SectionRequest(_Frozen):
        """ydk:entity:translator/SectionRequest."""

        song_title: StrictStr
        section_id: StrictStr
        section_name: StrictStr
        lines: Annotated[tuple[LineTarget, ...], Field(min_length=1)]
        voice: Voice
        register: Literal["everyday", "spoken", "poetic"]
        context: tuple[StrictStr, ...]
        preset: StrictStr
        repair: RepairNote | None = None


class TaggedDraft(_Frozen):
    """A usable draft tagged with its 0-based index and seed."""

    index: StrictInt = Field(ge=0)
    seed: StrictInt = Field(ge=0)
    draft: Draft


def _check_unusable(value: Mapping[str, int]) -> Mapping[str, int]:
    for reason, count in value.items():
        if reason not in UNUSABLE_REASONS:
            raise ValueError(f"unknown unusable reason: {reason}")
        if count < 0:
            raise ValueError(f"negative count for {reason}")
    return MappingProxyType(dict(value))


class DraftBatch(_Frozen):
    """ydk:entity:translator/DraftBatch."""

    drafts: tuple[TaggedDraft, ...]
    requested: StrictInt = Field(ge=0)
    unusable: Annotated[Mapping[StrictStr, StrictInt], AfterValidator(_check_unusable)]


class Effort(_Frozen):
    """ydk:entity:translator/Effort."""

    drafts: StrictInt = Field(default=40, ge=1, le=400)
    repair_attempts: StrictInt = Field(default=10, ge=10, le=10)
    repair_examples: StrictInt = Field(default=3, ge=1, le=3)
    keep: StrictInt = Field(default=5, ge=1)
    seed: StrictInt = Field(default=0, ge=0)


def draft_seed(seed: int, section: int, draft: int) -> int:
    """Seed of draft i of section k: seed + 10000k + i."""
    return seed + 10000 * section + draft


def repair_seed(seed: int, section: int, line: int, attempt: int) -> int:
    """Seed of repair attempt j (1-based) of line p of section k."""
    return seed + 10000 * section + 1000 + 20 * line + attempt
