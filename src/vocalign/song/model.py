"""Song model entities (ydk:entity:song/*) as frozen Pydantic models.

Field checks live here; cross-field checks are in vocalign.song.validity.
"""

import warnings
from collections.abc import Sequence
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr

ID_PATTERN = r"^[a-z0-9][a-z0-9-]{0,39}$"
HEBREW_LETTERS = "א-ת"

Gender = Literal["male", "female", "plural", "no_preference"]
Strength = Literal["strong", "normal", "weak"]
BendKind = Literal["split", "merge_next", "pickup_add", "pickup_drop"]
Lock = Literal["none", "candidate", "hand_written"]
Register = Literal["everyday", "spoken", "poetic"]
Seconds = Annotated[float, Field(strict=True, allow_inf_nan=False)]


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Voice(_Frozen):
    """ydk:entity:song/Voice"""

    singer: Gender
    addressee: Gender


class Note(_Frozen):
    """ydk:entity:song/Note"""

    pitch: StrictInt = Field(ge=0, le=127)
    onset: Seconds = Field(ge=0)
    length: Seconds = Field(gt=0)


class Slot(_Frozen):
    """ydk:entity:song/Slot"""

    english_syllable: StrictStr = Field(min_length=1, max_length=20)
    notes: tuple[Note, ...] = Field(min_length=1)
    strength: Strength
    phrase_start: StrictBool = False
    bends: tuple[BendKind, ...] = ()


class KeptText(_Frozen):
    """ydk:entity:song/KeptText"""

    english: StrictStr = Field(min_length=1, max_length=100)
    hebrew: StrictStr = Field(pattern=rf"^[{HEBREW_LETTERS} ]{{1,100}}$")
    first_slot: StrictInt = Field(ge=0)
    slot_count: StrictInt = Field(ge=1)


class Line(_Frozen):
    """ydk:entity:song/Line"""

    id: StrictStr = Field(pattern=ID_PATTERN)
    english: StrictStr = Field(min_length=1, max_length=300)
    rhyme_group: StrictStr | None = Field(default=None, pattern=r"^[A-Z]{1,2}$")
    slots: tuple[Slot, ...] = Field(min_length=1)
    kept_text: tuple[KeptText, ...] = ()
    lock: Lock = "none"
    locked_hebrew: StrictStr | None = None


class Section(_Frozen):
    """ydk:entity:song/Section"""

    id: StrictStr = Field(pattern=ID_PATTERN)
    name: StrictStr = Field(min_length=1, max_length=80)
    voice: Voice | None = None
    lines: tuple[Line, ...] = Field(min_length=1)


class PronunciationOverride(_Frozen):
    """ydk:entity:song/PronunciationOverride"""

    word: StrictStr = Field(pattern=rf"^[{HEBREW_LETTERS}]{{1,30}}$")
    line_id: StrictStr | None = None
    forms: tuple[StrictStr, ...] = Field(min_length=1, max_length=4)
    prefix_syllable: StrictBool | None = None


# "register" is the manifest field name; it only shadows ABCMeta.register,
# which no code here calls, so pydantic's shadowing warning is expected.
with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message='Field name "register"')

    class Song(_Frozen):
        """ydk:entity:song/Song"""

        format_version: Literal[1]
        title: StrictStr = Field(min_length=1, max_length=200)
        voice: Voice
        register: Register = "everyday"
        sections: tuple[Section, ...] = Field(min_length=1)
        pronunciation_overrides: tuple[PronunciationOverride, ...] = ()


def find_override(
    overrides: Sequence[PronunciationOverride], word: str, line_id: str | None
) -> PronunciationOverride | None:
    """Return the override for a normalized word (ydk:req:song/override-scope).

    A line-scoped override beats a song-wide one; None when nothing matches.
    """
    song_wide: PronunciationOverride | None = None
    for override in overrides:
        if override.word != word:
            continue
        if line_id is not None and override.line_id == line_id:
            return override
        if override.line_id is None:
            song_wide = override
    return song_wide
