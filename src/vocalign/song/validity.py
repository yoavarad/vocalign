"""Parse a song model and check every rule of ydk:req:song/model-validity.

All problems are collected and raised together as one SongModelInvalid.
Cross-field rules read the parsed JSON directly, so they run even when the
structure is wrong; a value of the wrong type is skipped by them, since the
structure check already reports it.
"""

from collections import Counter
from typing import NamedTuple

import pydantic

from vocalign.errors import EXIT_INVALID_INPUT, VocalignError
from vocalign.song.model import Song

STRESS = chr(0x02C8)  # IPA primary stress mark
VOWELS = "aeiou"
LOCKS = ("none", "candidate", "hand_written")
STRENGTHS = ("strong", "normal", "weak")
MIN_RHYME_LINES = 2
END_OF_LINE = object()  # marks "no next slot", unlike a next slot that is null

Raw = dict[str, object]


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

    Raises SongModelInvalid listing every problem: structure problems first,
    then cross-field problems in rule order.
    """
    song = None
    problems: list[Problem] = []
    try:
        song = Song.model_validate(data)
    except pydantic.ValidationError as exc:
        problems.extend(_structure_problems(exc))
    if isinstance(data, dict):
        problems.extend(
            [
                *_duplicate_ids(data),
                *_first_phrase_start(data),
                *_rhyme_groups(data),
                *_locks(data),
                *_kept_text(data),
                *_note_order(data),
                *_bends(data),
                *_overrides(data),
            ]
        )
    problems = list(dict.fromkeys(problems))
    if problems or song is None:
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


def _dicts(value: object) -> list[tuple[int, Raw]]:
    """The (index, item) pairs of a list that are objects; [] if not a list."""
    if not isinstance(value, list):
        return []
    return [(i, item) for i, item in enumerate(value) if isinstance(item, dict)]


def _int(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _number(value: object) -> float | None:
    if isinstance(value, int | float) and not isinstance(value, bool):
        return value
    return None


def _str(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _lines(data: Raw) -> list[tuple[str, Raw]]:
    return [
        (_pointer("sections", s, "lines", i), line)
        for s, section in _dicts(data.get("sections"))
        for i, line in _dicts(section.get("lines"))
    ]


def _duplicate_ids(data: Raw) -> list[Problem]:
    problems = []
    seen: dict[str, str] = {}
    for s, section in _dicts(data.get("sections")):
        where = _pointer("sections", s)
        section_id = _str(section.get("id"))
        if section_id is None:
            continue
        if section_id in seen:
            problems.append(
                Problem(
                    f"{where}/id",
                    f"section id '{section_id}' is already used by {seen[section_id]}.",
                )
            )
        else:
            seen[section_id] = where
    seen = {}
    for where, line in _lines(data):
        line_id = _str(line.get("id"))
        if line_id is None:
            continue
        if line_id in seen:
            problems.append(
                Problem(
                    f"{where}/id",
                    f"line id '{line_id}' is already used by {seen[line_id]}.",
                )
            )
        else:
            seen[line_id] = where
    return problems


def _first_phrase_start(data: Raw) -> list[Problem]:
    sections = data.get("sections")
    if not isinstance(sections, list) or not sections:
        return []
    first = sections[0]
    lines = first.get("lines") if isinstance(first, dict) else None
    if not isinstance(lines, list) or not lines or not isinstance(lines[0], dict):
        return []
    slots = lines[0].get("slots")
    if not isinstance(slots, list) or not slots or not isinstance(slots[0], dict):
        return []
    if slots[0].get("phrase_start", False) is not False:
        return []
    return [
        Problem(
            _pointer("sections", 0, "lines", 0, "slots", 0, "phrase_start"),
            "the first slot of the song must start a phrase.",
        )
    ]


def _rhyme_groups(data: Raw) -> list[Problem]:
    problems = []
    for s, section in _dicts(data.get("sections")):
        lines = _dicts(section.get("lines"))
        if any(
            not isinstance(line.get("rhyme_group"), str | None) for _, line in lines
        ):
            continue  # a wrong-typed label makes the counts unreliable
        counts = Counter(_str(line.get("rhyme_group")) for _, line in lines)
        for i, line in lines:
            group = _str(line.get("rhyme_group"))
            if group is not None and counts[group] < MIN_RHYME_LINES:
                problems.append(
                    Problem(
                        _pointer("sections", s, "lines", i, "rhyme_group"),
                        f"rhyme group '{group}' is used by only one "
                        f"line of section '{section.get('id')}'.",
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


def _locks(data: Raw) -> list[Problem]:
    problems = []
    for where, line in _lines(data):
        lock = line.get("lock", "none")
        locked = line.get("locked_hebrew")
        message = None
        if lock not in LOCKS:
            continue
        if lock == "none":
            if locked is not None:
                message = "locked_hebrew must be null when lock is none."
        elif locked is None:
            message = f"lock {lock} needs locked_hebrew."
        elif isinstance(locked, str):
            message = _hebrew_text_problem(locked)
        if message is not None:
            problems.append(Problem(f"{where}/locked_hebrew", message))
    return problems


def _range(kept: Raw) -> tuple[int, int] | None:
    first, count = _int(kept.get("first_slot")), _int(kept.get("slot_count"))
    if first is None or count is None or first < 0 or count < 1:
        return None
    return first, first + count


def _kept_text(data: Raw) -> list[Problem]:
    problems = []
    for where, line in _lines(data):
        slots = line.get("slots")
        if not isinstance(slots, list):
            continue
        inside: list[tuple[int, int, int]] = []
        for k, kept in _dicts(line.get("kept_text")):
            span = _range(kept)
            if span is None:
                continue
            start, end = span
            if end > len(slots):
                problems.append(
                    Problem(
                        f"{where}/kept_text/{k}",
                        f"kept text ends after slot {end - 1} but the line has "
                        f"{len(slots)} slot(s).",
                    )
                )
                continue
            for j, other_start, other_end in inside:
                if start < other_end and other_start < end:
                    problems.append(
                        Problem(
                            f"{where}/kept_text/{k}",
                            f"kept text overlaps {where}/kept_text/{j}.",
                        )
                    )
                    break
            inside.append((k, start, end))
    return problems


def _note_order(data: Raw) -> list[Problem]:
    problems = []
    for where, line in _lines(data):
        for i, slot in _dicts(line.get("slots")):
            notes = slot.get("notes")
            if not isinstance(notes, list):
                continue
            onsets = [
                _number(note.get("onset")) if isinstance(note, dict) else None
                for note in notes
            ]
            known = [onset for onset in onsets if onset is not None]
            if len(known) == len(onsets) and known != sorted(known):
                problems.append(
                    Problem(
                        f"{where}/slots/{i}/notes",
                        "notes must be ordered by onset.",
                    )
                )
    return problems


def _pitch(slot: Raw, index: int) -> int | None:
    notes = slot.get("notes")
    if not isinstance(notes, list) or not notes or not isinstance(notes[index], dict):
        return None
    return _int(notes[index].get("pitch"))


def _bends(data: Raw) -> list[Problem]:
    """Check bend placement per ydk:req:song/bend-kinds."""
    problems = []
    previous: object = None
    for where, line in _lines(data):
        slots = line.get("slots")
        if not isinstance(slots, list):
            previous = None
            continue
        for i, slot in enumerate(slots):
            if not isinstance(slot, dict):
                previous = None
                continue
            following = slots[i + 1] if i + 1 < len(slots) else END_OF_LINE
            bends = slot.get("bends", [])
            for b, kind in enumerate(bends if isinstance(bends, list) else []):
                message = (
                    f"{kind} is listed more than once."
                    if kind in bends[:b]
                    else _bend_problem(kind, slot, previous, following)
                )
                if message is not None:
                    problems.append(Problem(f"{where}/slots/{i}/bends/{b}", message))
            previous = slot
    return problems


def _bend_problem(
    kind: object, slot: Raw, previous: object, following: object
) -> str | None:
    if kind == "split":
        return _split_problem(slot)
    if kind == "merge_next":
        return _merge_problem(slot, following)
    if kind == "pickup_add" and slot.get("phrase_start", False) is False:
        return "pickup_add needs a slot that starts a phrase."
    if kind == "pickup_drop":
        return _pickup_drop_problem(slot, previous)
    return None


def _split_problem(slot: Raw) -> str | None:
    notes = slot.get("notes")
    if isinstance(notes, list) and len(notes) != 1:
        return "split needs a slot with exactly one note."
    return None


def _merge_problem(slot: Raw, following: object) -> str | None:
    if following is END_OF_LINE:
        return "merge_next needs a next slot in the same line."
    if not isinstance(following, dict):
        return None
    if following.get("phrase_start", False) is True:
        return "merge_next cannot join a slot that starts a phrase."
    last, first = _pitch(slot, -1), _pitch(following, 0)
    if last is not None and first is not None and last != first:
        return "merge_next needs the next slot to start on the same pitch."
    return None


def _pickup_drop_problem(slot: Raw, previous: object) -> str | None:
    strength = slot.get("strength")
    starts = slot.get("phrase_start", False)
    if strength not in STRENGTHS or not isinstance(starts, bool):
        return None
    after_weak_start = (
        isinstance(previous, dict)
        and previous.get("phrase_start") is True
        and previous.get("strength") == "weak"
    )
    if strength != "weak" or not (starts or after_weak_start):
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


def _overrides(data: Raw) -> list[Problem]:
    problems = []
    line_ids = {_str(line.get("id")) for _, line in _lines(data)}
    seen: dict[tuple[str, str | None], int] = {}
    for o, override in _dicts(data.get("pronunciation_overrides")):
        where = _pointer("pronunciation_overrides", o)
        word, line_id = _str(override.get("word")), override.get("line_id")
        if word is not None and (line_id is None or isinstance(line_id, str)):
            key = (word, line_id)
            if key in seen:
                scope = line_id or "the whole song"
                problems.append(
                    Problem(
                        where,
                        f"override for '{word}' in {scope} repeats "
                        f"/pronunciation_overrides/{seen[key]}.",
                    )
                )
            else:
                seen[key] = o
        if isinstance(line_id, str) and line_id not in line_ids:
            problems.append(
                Problem(
                    f"{where}/line_id",
                    f"line_id '{line_id}' names no line of the song.",
                )
            )
        raw_forms = override.get("forms")
        forms = raw_forms if isinstance(raw_forms, list) else []
        for f, form in enumerate(forms):
            if not isinstance(form, str):
                continue
            message = (
                f"form '{form}' is listed more than once."
                if form in forms[:f]
                else _form_problem(form)
            )
            if message is not None:
                problems.append(Problem(f"{where}/forms/{f}", message))
    return problems
