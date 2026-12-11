"""Phonology result entities (ydk:entity:phonology/*)."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

ToolName = Literal["renikud", "phonikud"]
UnreadableReason = Literal["no_vowel", "no_stress", "word_count_mismatch"]
Suffix = Literal["im", "ot", "ut", "ti", "nu", "tem", "ten", "it"]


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


class RhymeSound(_Entity):
    """ydk:entity:phonology/RhymeSound: the sounds rhyme grading compares."""

    tail: str
    onset: str
    previous_vowel: str
    open: bool
    suffix: Suffix | None = None


class WordSounds(_Entity):
    """ydk:entity:phonology/WordSounds: everything the scorer needs about one word."""

    written: str
    normalized: str
    readable: bool
    unreadable_reason: UnreadableReason | None = None
    forms: list[WordForm]
    source: Literal["tool", "override"]
    rhyme_sound: RhymeSound | None = None


class LineSounds(_Entity):
    """ydk:entity:phonology/LineSounds: result of analysing one line."""

    text: str
    tool: ToolName
    tool_output: str
    words: list[WordSounds]
