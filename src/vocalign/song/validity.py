"""Parse a song model and check every rule of ydk:req:song/model-validity.

All problems are collected and raised together as one SongModelInvalid.
"""

from collections import Counter
from typing import NamedTuple

import pydantic

from vocalign.errors import EXIT_INVALID_INPUT, VocalignError
from vocalign.song.model import Line, Slot, Song

STRESS = chr(0x02C8)  # IPA primary stress mark
VOWELS = "aeiou"


class Problem(NamedTuple):
    """One problem: a JSON pointer to the offending value and one sentence."""

    pointer: str
    message: str


class SongModelInvalid(VocalignError):
    """ydk:exception:song/SongModelInvalid"""

    def __init__(self, path: str, details: list[Problem]) -> None:
        super().__init__(
            "SONG_MODEL_INVALID",
            f"{path}: {len(details)} problem(s) in the song model",
            [f"{p.pointer}: {p.message}" for p in details],
            EXIT_INVALID_INPUT,
        )
        self.path = path
        self.details = details


def parse_song(data: object, path: str = "song model") -> Song:
    """Validate parsed song JSON and return the frozen Song.

    Raises SongModelInvalid listing every problem. Cross-field rules run only
    once the structure is valid, since they need the typed model.
    """
    try:
        song = Song.model_validate(data)
    except pydantic.ValidationError as exc:
        raise SongModelInvalid(path, _structure_problems(exc)) from None
    problems = [
        *_duplicate_ids(song),
        *_first_phrase_start(song),
        *_rhyme_groups(song),
        *_locks(song),
        *_kept_text(song),
        *_note_order(song),
        *_bends(song),
        *_overrides(song),
    ]
    if problems:
        raise SongModelInvalid(path, problems)
    return song


def _pointer(*parts: object) -> str:
    return "".join(
        "/" + str(part).replace("~", "~0").replace("/", "~1") for part in parts
    )


def _sentence(text: str) -> str:
    return text if text.endswith((".", "!", "?")) else text + "."


def _structure_problems(exc: pydantic.ValidationError) -> list[Problem]:
    errors = exc.errors()
    locs = [error["loc"] for error in errors]
    return [
        Problem(_pointer(*error["loc"]), _sentence(error["msg"]))
        for error in errors
        # Pydantic also reports a too-short tuple when its items failed.
        if not (
            error["type"] == "too_short"
            and any(
                len(loc) > len(error["loc"])
                and loc[: len(error["loc"])] == error["loc"]
                for loc in locs
            )
        )
    ]


def _lines(song: Song) -> list[tuple[str, Line]]:
    return [
        (_pointer("sections", s, "lines", i), line)
        for s, section in enumerate(song.sections)
        for i, line in enumerate(section.lines)
    ]


def _duplicate_ids(song: Song) -> list[Problem]:
    problems = []
    seen: dict[str, str] = {}
    for s, section in enumerate(song.sections):
        where = _pointer("sections", s)
        if section.id in seen:
            problems.append(
                Problem(
                    f"{where}/id",
                    f"section id '{section.id}' is already used by {seen[section.id]}.",
                )
            )
        else:
            seen[section.id] = where
    seen = {}
    for where, line in _lines(song):
        if line.id in seen:
            problems.append(
                Problem(
                    f"{where}/id",
                    f"line id '{line.id}' is already used by {seen[line.id]}.",
                )
            )
        else:
            seen[line.id] = where
    return problems


def _first_phrase_start(song: Song) -> list[Problem]:
    if song.sections[0].lines[0].slots[0].phrase_start:
        return []
    return [
        Problem(
            _pointer("sections", 0, "lines", 0, "slots", 0, "phrase_start"),
            "the first slot of the song must start a phrase.",
        )
    ]


def _rhyme_groups(song: Song) -> list[Problem]:
    problems = []
    for s, section in enumerate(song.sections):
        counts = Counter(line.rhyme_group for line in section.lines)
        for i, line in enumerate(section.lines):
            if line.rhyme_group is not None and counts[line.rhyme_group] < 2:
                problems.append(
                    Problem(
                        _pointer("sections", s, "lines", i, "rhyme_group"),
                        f"rhyme group '{line.rhyme_group}' is used by only one "
                        f"line of section '{section.id}'.",
                    )
                )
    return problems


def _hebrew_text_problem(text: str) -> str | None:
    """Return why text breaks the draft text rules, or None."""
    if not text.strip():
        return "locked_hebrew must not be empty when the line is locked."
    if "\n" in text or "\r" in text:
        return "locked_hebrew must not contain a newline."
    if any(c.isalpha() and not "א" <= c <= "ת" for c in text):
        return "locked_hebrew must not contain letters other than Hebrew."
    return None


def _locks(song: Song) -> list[Problem]:
    problems = []
    for where, line in _lines(song):
        if line.lock == "none":
            if line.locked_hebrew is not None:
                message = "locked_hebrew must be null when lock is none."
                problems.append(Problem(f"{where}/locked_hebrew", message))
        elif line.locked_hebrew is None:
            message = f"lock {line.lock} needs locked_hebrew."
            problems.append(Problem(f"{where}/locked_hebrew", message))
        elif (message := _hebrew_text_problem(line.locked_hebrew)) is not None:
            problems.append(Problem(f"{where}/locked_hebrew", message))
    return problems


def _kept_text(song: Song) -> list[Problem]:
    problems = []
    for where, line in _lines(song):
        for k, kept in enumerate(line.kept_text):
            end = kept.first_slot + kept.slot_count
            if end > len(line.slots):
                problems.append(
                    Problem(
                        f"{where}/kept_text/{k}",
                        f"kept text ends after slot {end - 1} but the line has "
                        f"{len(line.slots)} slot(s).",
                    )
                )
                continue
            for j, other in enumerate(line.kept_text[:k]):
                if other.first_slot + other.slot_count > len(line.slots):
                    continue  # already reported as outside the line
                if (
                    kept.first_slot < other.first_slot + other.slot_count
                    and other.first_slot < end
                ):
                    problems.append(
                        Problem(
                            f"{where}/kept_text/{k}",
                            f"kept text overlaps {where}/kept_text/{j}.",
                        )
                    )
                    break
    return problems


def _note_order(song: Song) -> list[Problem]:
    problems = []
    for where, line in _lines(song):
        for i, slot in enumerate(line.slots):
            onsets = [note.onset for note in slot.notes]
            if onsets != sorted(onsets):
                problems.append(
                    Problem(
                        f"{where}/slots/{i}/notes",
                        "notes must be ordered by onset.",
                    )
                )
    return problems


def _bends(song: Song) -> list[Problem]:
    """Check bend placement per ydk:req:song/bend-kinds."""
    problems = []
    previous: Slot | None = None
    for where, line in _lines(song):
        for i, slot in enumerate(line.slots):
            following = line.slots[i + 1] if i + 1 < len(line.slots) else None
            for b, kind in enumerate(slot.bends):
                message = (
                    f"{kind} is listed more than once."
                    if kind in slot.bends[:b]
                    else _bend_problem(kind, slot, previous, following)
                )
                if message is not None:
                    problems.append(Problem(f"{where}/slots/{i}/bends/{b}", message))
            previous = slot
    return problems


def _bend_problem(
    kind: str, slot: Slot, previous: Slot | None, following: Slot | None
) -> str | None:
    if kind == "split":
        if len(slot.notes) != 1:
            return "split needs a slot with exactly one note."
    elif kind == "merge_next":
        if following is None:
            return "merge_next needs a next slot in the same line."
        if following.phrase_start:
            return "merge_next cannot join a slot that starts a phrase."
        if slot.notes[-1].pitch != following.notes[0].pitch:
            return "merge_next needs the next slot to start on the same pitch."
    elif kind == "pickup_add":
        if not slot.phrase_start:
            return "pickup_add needs a slot that starts a phrase."
    elif kind == "pickup_drop":
        after_weak_start = (
            previous is not None
            and previous.phrase_start
            and previous.strength == "weak"
        )
        if slot.strength != "weak" or not (slot.phrase_start or after_weak_start):
            return (
                "pickup_drop needs a weak slot that starts a phrase "
                "or follows a weak phrase start."
            )
    return None


def _form_problem(form: str) -> str | None:
    if form.count(STRESS) != 1:
        return f"form '{form}' needs exactly one stress mark '{STRESS}'."
    for syllable in form.split("."):
        if STRESS in syllable[1:]:
            return f"form '{form}' must put '{STRESS}' at the start of a syllable."
        if not any(vowel in syllable for vowel in VOWELS):
            return f"form '{form}' has a syllable without a vowel."
    return None


def _overrides(song: Song) -> list[Problem]:
    problems = []
    line_ids = {line.id for _, line in _lines(song)}
    seen: dict[tuple[str, str | None], int] = {}
    for o, override in enumerate(song.pronunciation_overrides):
        where = _pointer("pronunciation_overrides", o)
        key = (override.word, override.line_id)
        if key in seen:
            scope = override.line_id or "the whole song"
            problems.append(
                Problem(
                    where,
                    f"override for '{override.word}' in {scope} repeats "
                    f"/pronunciation_overrides/{seen[key]}.",
                )
            )
        else:
            seen[key] = o
        if override.line_id is not None and override.line_id not in line_ids:
            problems.append(
                Problem(
                    f"{where}/line_id",
                    f"line_id '{override.line_id}' names no line of the song.",
                )
            )
        for f, form in enumerate(override.forms):
            message = (
                f"form '{form}' is listed more than once."
                if form in override.forms[:f]
                else _form_problem(form)
            )
            if message is not None:
                problems.append(Problem(f"{where}/forms/{f}", message))
    return problems
