"""Phonology result entities (ydk:entity:phonology/*)."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

ToolName = Literal["renikud", "phonikud"]
UnreadableReason = Literal["no_vowel", "no_stress", "word_count_mismatch"]


class _Entity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Syllable(_Entity):
    """ydk:entity:phonology/Syllable: one vowel, no stress mark in phonemes."""

    phonemes: str
    stressed: bool
    prefix: bool


class WordForm(_Entity):
    """ydk:entity:phonology/WordForm: one allowed syllabification of a word."""

    syllables: list[Syllable] = Field(min_length=1)
    optional_dropped: int = Field(ge=0)

    @model_validator(mode="after")
    def _one_stressed(self) -> Self:
        if sum(syllable.stressed for syllable in self.syllables) != 1:
            raise ValueError("a word form has exactly one stressed syllable")
        return self


class WordSounds(_Entity):
    """ydk:entity:phonology/WordSounds: everything the scorer needs about one word.

    rhyme_sound stays None until the rhyme-sound rules land (T-phon-forms).
    """

    written: str
    normalized: str
    readable: bool
    unreadable_reason: UnreadableReason | None = None
    forms: list[WordForm]
    source: Literal["tool", "override"]
    rhyme_sound: None = None


class LineSounds(_Entity):
    """ydk:entity:phonology/LineSounds: result of analysing one line."""

    text: str
    tool: ToolName
    tool_output: str
    words: list[WordSounds]
