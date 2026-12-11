"""Named soft-score weights shipped with the package (ydk:entity:scorer/Preset)."""

from importlib import resources
from typing import Literal, Self, get_args

import pydantic
from pydantic import BaseModel, ConfigDict, Field, NonNegativeFloat, model_validator

from vocalign.errors import EXIT_INVALID_INPUT, VocalignError
from vocalign.song.model import BendKind

RhymeGrade = Literal["rich", "plain", "weak", "none"]
DEFAULT_PRESET = "song-feel"
_PRESET_SUFFIX = ".json"


class Preset(BaseModel):
    """ydk:entity:scorer/Preset: penalties per rhyme grade, bend and clash."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9-]{0,39}$")
    min_rhyme_grade: Literal["rich", "plain", "weak"]
    rhyme_penalty: dict[RhymeGrade, NonNegativeFloat]
    bend_penalty: dict[BendKind, NonNegativeFloat]
    normal_clash_penalty: NonNegativeFloat
    max_form_combinations: int = Field(ge=1, le=4096)
    story_weight: NonNegativeFloat
    story_floor_penalty: NonNegativeFloat
    story_contradiction_limit: float = Field(ge=0, le=1)
    story_similarity_floor: float = Field(ge=-1, le=1)
    naturalness_weight: NonNegativeFloat

    @model_validator(mode="after")
    def _every_key_present(self) -> Self:
        for field, keys in (
            ("rhyme_penalty", get_args(RhymeGrade)),
            ("bend_penalty", get_args(BendKind)),
        ):
            missing = [key for key in keys if key not in getattr(self, field)]
            if missing:
                raise ValueError(f"{field} lacks {', '.join(missing)}")
        return self


class PresetInvalid(VocalignError):
    """ydk:exception:scorer/PresetInvalid"""

    def __init__(self, name: str, reason: str, available: list[str]) -> None:
        super().__init__(
            "PRESET_INVALID",
            f"preset '{name}': {reason}",
            [],
            EXIT_INVALID_INPUT,
        )
        self.name = name
        self.reason = reason
        self.available = available


def shipped_presets() -> list[str]:
    """Ids of the presets shipped with the package, sorted."""
    folder = resources.files(__package__).joinpath("presets")
    return sorted(
        entry.name.removesuffix(_PRESET_SUFFIX)
        for entry in folder.iterdir()
        if entry.name.endswith(_PRESET_SUFFIX)
    )


def load_preset(name: str = DEFAULT_PRESET) -> Preset:
    """Load a shipped preset by id, or raise PresetInvalid."""
    available = shipped_presets()
    if name not in available:
        raise PresetInvalid(
            name, f"unknown preset (shipped: {', '.join(available)})", available
        )
    text = (
        resources.files(__package__)
        .joinpath("presets", name + _PRESET_SUFFIX)
        .read_text(encoding="utf-8")
    )
    return preset_from_json(name, text)


def preset_from_json(name: str, text: str) -> Preset:
    """Parse a preset file; raise PresetInvalid naming the first broken rule."""
    try:
        preset = Preset.model_validate_json(text)
    except pydantic.ValidationError as exc:
        error = exc.errors()[0]
        where = ".".join(str(part) for part in error["loc"]) or "preset"
        raise PresetInvalid(
            name,
            f"{where}: {error['msg'].removeprefix('Value error, ')}",
            shipped_presets(),
        ) from None
    if preset.name != name:
        raise PresetInvalid(name, f"name: file says '{preset.name}'", shipped_presets())
    return preset
