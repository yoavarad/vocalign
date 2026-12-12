"""Write, load and summarize a ratings file (ydk:contract:ratings/RatingsStore)."""

import json
import math
import re
from collections.abc import Collection, Iterator
from pathlib import Path

import pydantic

from vocalign.errors import EXIT_INVALID_INPUT, VocalignError, write_text
from vocalign.ratings.model import LineRating, Ratings, SectionRating
from vocalign.song import Draft, Song
from vocalign.song.model import HEBREW_LETTERS
from vocalign.song.store import _load_json
from vocalign.song.validity import Problem, _pointer, _structure_problems

_VOWEL_MARKS = re.compile("[\u0591-\u05bd\u05bf\u05c1\u05c2\u05c4\u05c5\u05c7]")
_HEBREW_LETTER = re.compile(f"[{HEBREW_LETTERS}]")


class RatingsInvalid(VocalignError):
    """ydk:exception:ratings/RatingsInvalid"""

    def __init__(self, path: str, details: list[Problem]) -> None:
        super().__init__(
            "RATINGS_INVALID",
            f"{path}: {len(details)} problem(s) in the ratings file",
            [f"{p.pointer}: {p.message}" for p in details],
            EXIT_INVALID_INPUT,
        )
        self.path = path
        self.details = details


def write_template(
    song: Song,
    picked: Draft,
    run_id: str,
    rater: str,
    path: str | Path,
    *,
    flagged: Collection[str],
) -> Ratings:
    """Write an unrated ratings file for every translated section.

    A section is translated when any of its lines is in `picked` or in `flagged`
    (line ids). A locked line carries the song model's Hebrew; a line with no
    candidate has empty Hebrew.
    """
    sections = []
    for section in song.sections:
        if not any(
            line.id in picked.lines or line.id in flagged for line in section.lines
        ):
            continue
        lines = []
        for line in section.lines:
            hebrew = picked.lines.get(line.id, line.locked_hebrew or "")
            lines.append(
                LineRating(
                    line_id=line.id,
                    english=line.english,
                    hebrew_delivered=hebrew,
                    hebrew_sung=hebrew,
                    flagged=line.id in flagged,
                )
            )
        sections.append(SectionRating(section_id=section.id, lines=tuple(lines)))
    ratings = Ratings(
        format_version=1,
        run_id=run_id,
        song_title=song.title,
        rater=rater,
        sections=tuple(sections),
    )
    text = json.dumps(ratings.model_dump(mode="json"), ensure_ascii=False, indent=2)
    write_text(path, text + "\n")
    return ratings


def load(path: str | Path) -> Ratings:
    """Read and validate a ratings file, or raise RatingsInvalid."""
    data, problems = _load_json(path)
    if problems and data is None:
        raise RatingsInvalid(str(path), problems)
    ratings = None
    try:
        ratings = Ratings.model_validate(data)
    except pydantic.ValidationError as exc:
        problems.extend(_structure_problems(exc))
    problems.extend(_rule_problems(data))
    if problems or ratings is None:
        raise RatingsInvalid(str(path), problems)
    return ratings


def summarize(ratings: Ratings, section_id: str) -> dict[str, int | bool]:
    """Decision-point numbers for one section (ydk:req:translator/decision-point)."""
    section = next((s for s in ratings.sections if s.section_id == section_id), None)
    if section is None:
        raise ValueError(f"no section '{section_id}' in the ratings")
    lines = len(section.lines)
    singable = sum(
        bool(line.hebrew_delivered)
        and "hard_to_sing" not in line.reasons
        and _plain(line.hebrew_sung) == _plain(line.hebrew_delivered)
        for line in section.lines
    )
    would_play = section.would_play_to_friends is True
    return {
        "lines": lines,
        "singable_unedited": singable,
        "would_play": would_play,
        "passes": would_play and singable >= math.ceil(0.75 * lines),
    }


def _plain(text: str) -> str:
    """Text without vowel marks and with single spaces."""
    return " ".join(_VOWEL_MARKS.sub("", text).split())


def _objects(value: object, *path: object) -> Iterator[tuple[tuple[object, ...], dict]]:
    """Each object in a list, with its location; nothing if not a list."""
    if isinstance(value, list):
        for index, item in enumerate(value):
            if isinstance(item, dict):
                yield (*path, index), item


def _rule_problems(data: object) -> list[Problem]:
    """The rules of ydk:req:ratings/ratings-file that types alone do not check."""
    if not isinstance(data, dict):
        return []
    problems: list[Problem] = []
    rated = False
    version = data.get("format_version")
    # Literal[1] also accepts true and 1.0.
    if version == 1 and type(version) is not int:
        problems.append(
            Problem(_pointer("format_version"), "the version must be the number 1.")
        )
    for where, section in _objects(data.get("sections"), "sections"):
        rated |= any(
            section.get(key) is not None
            for key in ("singability", "fun", "would_play_to_friends")
        )
        for at, line in _objects(section.get("lines"), *where, "lines"):
            rated |= bool(line.get("bad")) or bool(line.get("reasons"))
            problems.extend(_line_problems(line, at))
    if rated and data.get("rater") == "":
        problems.append(
            Problem(_pointer("rater"), "a rated file needs a rater nickname.")
        )
    return problems


def _line_problems(line: dict, at: tuple[object, ...]) -> Iterator[Problem]:
    bad = line.get("bad", False)
    reasons = line.get("reasons", [])
    if isinstance(reasons, list):
        if bad is True and not reasons:
            yield Problem(_pointer(*at, "reasons"), "a bad line needs a reason.")
        if bad is False and reasons:
            yield Problem(
                _pointer(*at, "reasons"), "a line that is not bad takes no reason."
            )
        for index, reason in enumerate(reasons):
            if reason in reasons[:index]:
                yield Problem(
                    _pointer(*at, "reasons", index), "the reason is repeated."
                )
    sung = line.get("hebrew_sung")
    # Unedited text is accepted as delivered, even empty (no candidate), so a
    # fresh template always loads.
    if not isinstance(sung, str) or sung == line.get("hebrew_delivered"):
        return
    if not _HEBREW_LETTER.search(sung) or any(
        c.isalpha() and not _HEBREW_LETTER.match(c) for c in sung
    ):
        yield Problem(
            _pointer(*at, "hebrew_sung"),
            "the text must be Hebrew and must not be empty.",
        )
