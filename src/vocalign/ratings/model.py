"""Ratings file entities (ydk:entity:ratings/*) as frozen Pydantic models."""

from typing import Literal

from pydantic import Field, StrictBool, StrictInt, StrictStr

from vocalign.song.model import _Frozen

Reason = Literal["hard_to_sing", "unnatural", "story_lost", "rhyme", "other"]


class LineRating(_Frozen):
    """ydk:entity:ratings/LineRating"""

    line_id: StrictStr
    english: StrictStr
    hebrew_delivered: StrictStr
    hebrew_sung: StrictStr
    flagged: StrictBool
    bad: StrictBool = False
    reasons: tuple[Reason, ...] = ()
    note: StrictStr = ""


class SectionRating(_Frozen):
    """ydk:entity:ratings/SectionRating"""

    section_id: StrictStr
    singability: StrictInt | None = Field(default=None, ge=1, le=5)
    fun: StrictInt | None = Field(default=None, ge=1, le=5)
    would_play_to_friends: StrictBool | None = None
    note: StrictStr = ""
    lines: tuple[LineRating, ...] = Field(min_length=1)


class Ratings(_Frozen):
    """ydk:entity:ratings/Ratings"""

    format_version: Literal[1]
    run_id: StrictStr
    song_title: StrictStr
    rater: StrictStr = Field(pattern=r"^([A-Za-z0-9_-]{1,20})?$")
    sections: tuple[SectionRating, ...]
