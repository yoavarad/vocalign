"""Load a song model and a draft from JSON files (ydk:contract:song/SongModelStore)."""

import json
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType
from typing import Annotated, Literal

import pydantic
from pydantic import AfterValidator, StrictStr

from vocalign.errors import EXIT_INVALID_INPUT, VocalignError, read_text
from vocalign.song.model import Song, _Frozen
from vocalign.song.validity import (
    Problem,
    SongModelInvalid,
    _pointer,
    _structure_problems,
    parse_song,
)


class Draft(_Frozen):
    """ydk:entity:scorer/Draft"""

    format_version: Literal[1]
    lines: Annotated[
        Mapping[StrictStr, StrictStr],
        AfterValidator(lambda v: MappingProxyType(dict(v))),
    ]


class DraftInvalid(VocalignError):
    """ydk:exception:scorer/DraftInvalid"""

    def __init__(self, path: str, details: list[Problem]) -> None:
        super().__init__(
            "DRAFT_INVALID",
            f"{path}: {len(details)} problem(s) in the draft",
            [f"{p.pointer}: {p.message}" for p in details],
            EXIT_INVALID_INPUT,
        )
        self.path = path
        self.details = details


class _Object(dict[str, object]):
    repeated: list[str]


def _object(pairs: list[tuple[str, object]]) -> _Object:
    obj = _Object(pairs)
    counts = Counter(key for key, _ in pairs)
    obj.repeated = [key for key in obj if counts[key] > 1]
    return obj


def _repeated_keys(data: object, path: tuple[object, ...] = ()) -> list[Problem]:
    problems: list[Problem] = []
    if isinstance(data, _Object):
        problems.extend(
            Problem(_pointer(*path, key), f"key '{key}' appears more than once.")
            for key in data.repeated
        )
    if isinstance(data, dict):
        for key, value in data.items():
            problems.extend(_repeated_keys(value, (*path, key)))
    elif isinstance(data, list):
        for index, value in enumerate(data):
            problems.extend(_repeated_keys(value, (*path, index)))
    return problems


def _load_json(path: str | Path) -> tuple[object, list[Problem]]:
    text = read_text(path).removeprefix("﻿")
    try:
        data = json.loads(text, object_pairs_hook=_object)
    except json.JSONDecodeError as exc:
        return None, [
            Problem(
                "",
                f"the file is not valid JSON: {exc.msg} at line {exc.lineno} "
                f"column {exc.colno}.",
            )
        ]
    return data, _repeated_keys(data)


def load_song(path: str | Path) -> Song:
    """Read and validate a song model file, or raise SongModelInvalid."""
    data, problems = _load_json(path)
    if problems and data is None:
        raise SongModelInvalid(str(path), problems)
    try:
        song = parse_song(data, path=str(path))
    except SongModelInvalid as exc:
        raise SongModelInvalid(str(path), problems + exc.details) from None
    if problems:
        raise SongModelInvalid(str(path), problems)
    return song


def _text_problem(text: str) -> str | None:
    if not text.strip():
        return "the text must not be empty."
    if text.splitlines() != [text]:
        return "the text must not contain a newline."
    if any(c.isalpha() and not "א" <= c <= "ת" for c in text):
        return "the text must not contain letters other than Hebrew."
    return None


def load_draft(path: str | Path, song: Song) -> Draft:
    """Read and validate a draft file against the song, or raise DraftInvalid."""
    data, problems = _load_json(path)
    if problems and data is None:
        raise DraftInvalid(str(path), problems)
    draft = None
    try:
        draft = Draft.model_validate(data)
    except pydantic.ValidationError as exc:
        problems.extend(_structure_problems(exc))
    locks = {line.id: line.lock for section in song.sections for line in section.lines}
    lines = data.get("lines") if isinstance(data, dict) else None
    if isinstance(lines, dict):
        for line_id, text in lines.items():
            pointer = _pointer("lines", line_id)
            if line_id not in locks:
                problems.append(
                    Problem(pointer, f"line id '{line_id}' names no line of the song.")
                )
            elif locks[line_id] != "none":
                problems.append(
                    Problem(
                        pointer,
                        f"line '{line_id}' is locked; its Hebrew comes from the "
                        "song model.",
                    )
                )
            if isinstance(text, str):
                message = _text_problem(text)
                if message is not None:
                    problems.append(Problem(pointer, message))
    problems = list(dict.fromkeys(problems))
    if problems or draft is None:
        raise DraftInvalid(str(path), problems)
    return draft
