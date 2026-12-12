"""Ratings template, validation and decision summary (ydk:test:ratings/ratings.unit).

No stubs. All lines are invented; Hebrew is written with escapes.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from vocalign.errors import InputFileUnreadable, OutputFileUnwritable
from vocalign.ratings import RatingsInvalid, load, summarize, write_template
from vocalign.song import Draft, Song

WORD = "\u05e9\u05dc\u05d5\u05dd"  # shin lamed vav mem
OTHER = "\u05d1\u05d9\u05ea"  # bet yod tav
MARKED = "\u05e9\u05c1\u05b8\u05dc\u05d5\u05b9\u05dd"  # WORD with vowel marks
DELIVERED = f"{WORD} {OTHER}"


def _line(line_id: str, **extra: object) -> dict[str, Any]:
    slot = {
        "english_syllable": "la",
        "notes": [{"pitch": 60, "onset": 0.0, "length": 0.5}],
        "strength": "normal",
        "phrase_start": True,
    }
    return {"id": line_id, "english": f"line {line_id}", "slots": [slot], **extra}


def _song() -> Song:
    return Song.model_validate(
        {
            "format_version": 1,
            "title": "Test song",
            "voice": {"singer": "male", "addressee": "female"},
            "sections": [
                {
                    "id": "verse",
                    "name": "Verse",
                    "lines": [
                        _line("v1"),
                        _line("v2"),
                        _line("v3", lock="hand_written", locked_hebrew=OTHER),
                        _line("v4"),
                    ],
                },
                {"id": "chorus", "name": "Chorus", "lines": [_line("c1")]},
            ],
        }
    )


def _template(tmp_path: Path, rater: str = "") -> Path:
    path = tmp_path / "ratings.json"
    draft = Draft(format_version=1, lines={"v1": DELIVERED, "v2": WORD})
    write_template(_song(), draft, "run-1", rater, path, flagged={"v2", "v4"})
    return path


def _data(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _save(path: Path, data: object) -> None:
    path.write_text(json.dumps(data), encoding="utf-8")


def _problems(path: Path) -> list[str]:
    with pytest.raises(RatingsInvalid) as caught:
        load(path)
    assert caught.value.code == "RATINGS_INVALID"
    assert caught.value.exit_code == 2
    return caught.value.problems


def _pointers(problems: list[str]) -> list[str]:
    return sorted(problem.split(": ")[0] for problem in problems)


def test_template_loads_unrated(tmp_path: Path) -> None:
    path = tmp_path / "ratings.json"
    draft = Draft(format_version=1, lines={"v1": DELIVERED, "v2": WORD})
    written = write_template(
        _song(), draft, "run-1", "dana", path, flagged={"v2", "v4"}
    )

    ratings = load(path)

    assert ratings == written
    assert (ratings.format_version, ratings.run_id) == (1, "run-1")
    assert (ratings.song_title, ratings.rater) == ("Test song", "dana")
    # The chorus was not translated, so it is not rated.
    [section] = ratings.sections
    assert section.section_id == "verse"
    assert section.singability is None
    assert section.fun is None
    assert section.would_play_to_friends is None
    assert [line.line_id for line in section.lines] == ["v1", "v2", "v3", "v4"]
    assert [line.hebrew_delivered for line in section.lines] == [
        DELIVERED,
        WORD,
        OTHER,
        "",
    ]
    assert all(line.hebrew_sung == line.hebrew_delivered for line in section.lines)
    assert [line.flagged for line in section.lines] == [False, True, False, True]
    assert not any(line.bad or line.reasons or line.note for line in section.lines)
    assert section.lines[0].english == "line v1"


def test_template_file_format(tmp_path: Path) -> None:
    raw = _template(tmp_path).read_bytes()

    text = raw.decode("utf-8")
    assert WORD in text
    assert "\\u" not in text
    assert b"\r" not in raw
    assert text.startswith('{\n  "format_version": 1,\n')
    assert text.endswith("}\n")


def test_template_unwritable(tmp_path: Path) -> None:
    draft = Draft(format_version=1, lines={"v1": WORD})

    with pytest.raises(OutputFileUnwritable):
        write_template(
            _song(), draft, "run-1", "", tmp_path / "no" / "r.json", flagged=set()
        )


def test_problems_all_listed(tmp_path: Path) -> None:
    path = _template(tmp_path, "dana")
    data = _data(path)
    section = data["sections"][0]
    section["singability"] = 6
    section["fun"] = 0
    lines = section["lines"]
    lines[0]["bad"] = True
    lines[1]["reasons"] = ["rhyme", "rhyme", "boring"]
    lines[2]["hebrew_sung"] = "  "
    lines[3]["hebrew_sung"] = "abc"
    lines[3]["mood"] = 1
    data["extra"] = True
    _save(path, data)

    problems = _problems(path)

    base = "/sections/0/lines"
    assert set(_pointers(problems)) == {
        "/extra",
        "/sections/0/singability",
        "/sections/0/fun",
        f"{base}/0/reasons",
        f"{base}/1/reasons",
        f"{base}/1/reasons/1",
        f"{base}/1/reasons/2",
        f"{base}/2/hebrew_sung",
        f"{base}/3/hebrew_sung",
        f"{base}/3/mood",
    }


def test_delivered_line_must_be_sung(tmp_path: Path) -> None:
    path = _template(tmp_path)
    data = _data(path)
    data["sections"][0]["lines"][0]["hebrew_sung"] = ""
    data["sections"][0]["lines"][1]["hebrew_sung"] = "..."
    _save(path, data)

    assert _pointers(_problems(path)) == [
        "/sections/0/lines/0/hebrew_sung",
        "/sections/0/lines/1/hebrew_sung",
    ]


@pytest.mark.parametrize(
    "rating",
    [
        ("singability", 3),
        ("fun", 3),
        ("would_play_to_friends", False),
        ("bad", True),
    ],
)
def test_rating_needs_a_rater(tmp_path: Path, rating: tuple[str, object]) -> None:
    path = _template(tmp_path)
    data = _data(path)
    key, value = rating
    if key == "bad":
        data["sections"][0]["lines"][0] |= {"bad": True, "reasons": ["other"]}
    else:
        data["sections"][0][key] = value
    _save(path, data)

    assert _pointers(_problems(path)) == ["/rater"]


@pytest.mark.parametrize("rater", ["two words", "x" * 21, "dana\n"])
def test_malformed_rater(tmp_path: Path, rater: str) -> None:
    path = _template(tmp_path)
    data = _data(path)
    data["rater"] = rater
    _save(path, data)

    assert _pointers(_problems(path)) == ["/rater"]


@pytest.mark.parametrize(
    ("text", "pointer"),
    [
        ("{", ""),
        ("[]", ""),
        ('{"format_version": 2}', "/format_version"),
    ],
)
def test_not_a_ratings_file(tmp_path: Path, text: str, pointer: str) -> None:
    path = tmp_path / "r.json"
    path.write_text(text, encoding="utf-8")

    assert pointer in _pointers(_problems(path))


def test_repeated_key(tmp_path: Path) -> None:
    path = _template(tmp_path)
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("{", '{"rater": "",', 1), encoding="utf-8")

    assert _pointers(_problems(path)) == ["/rater"]


def test_missing_file(tmp_path: Path) -> None:
    with pytest.raises(InputFileUnreadable):
        load(tmp_path / "none.json")


def _rated(
    tmp_path: Path, sung: list[str], hard: int = 0, would_play: bool | None = True
) -> dict[str, Any]:
    """Rate a section of len(sung) lines; the first `hard` are hard to sing."""
    path = tmp_path / "rated.json"
    lines = [
        {
            "line_id": f"l{i}",
            "english": "a line",
            "hebrew_delivered": DELIVERED,
            "hebrew_sung": text,
            "flagged": False,
            "bad": i < hard,
            "reasons": ["hard_to_sing"] if i < hard else [],
        }
        for i, text in enumerate(sung)
    ]
    section = {"section_id": "verse", "would_play_to_friends": would_play}
    _save(
        path,
        {
            "format_version": 1,
            "run_id": "run-1",
            "song_title": "Test song",
            "rater": "dana",
            "sections": [{**section, "lines": lines}],
        },
    )
    return summarize(load(path), "verse")


def test_vowel_marks_and_spaces_are_not_edits(tmp_path: Path) -> None:
    sung = [f"  {MARKED}   {OTHER} "]

    assert _rated(tmp_path, sung)["singable_unedited"] == 1


@pytest.mark.parametrize(
    ("edited", "hard", "passes"),
    [(2, 0, True), (3, 0, False), (1, 1, True), (1, 2, False)],
)
def test_decision(tmp_path: Path, edited: int, hard: int, passes: bool) -> None:
    # Hard lines come first, edited lines last.
    sung = [DELIVERED] * (8 - edited) + [WORD] * edited

    assert _rated(tmp_path, sung, hard) == {
        "lines": 8,
        "singable_unedited": 8 - edited - hard,
        "would_play": True,
        "passes": passes,
    }


@pytest.mark.parametrize("would_play", [False, None])
def test_decision_needs_would_play(tmp_path: Path, would_play: bool | None) -> None:
    result = _rated(tmp_path, [DELIVERED] * 8, would_play=would_play)

    assert (result["would_play"], result["passes"]) == (False, False)


def test_other_reasons_do_not_block(tmp_path: Path) -> None:
    path = _template(tmp_path, "dana")
    data = _data(path)
    data["sections"][0]["lines"][0] |= {"bad": True, "reasons": ["rhyme"]}
    _save(path, data)

    result = summarize(load(path), "verse")

    # v4 has nothing delivered, so it never counts.
    assert (result["lines"], result["singable_unedited"]) == (4, 3)


def test_unknown_section(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="chorus"):
        summarize(load(_template(tmp_path)), "chorus")


def test_template_with_letterless_delivery_loads(tmp_path: Path) -> None:
    path = tmp_path / "r.json"
    draft = Draft(format_version=1, lines={"v1": "..."})

    write_template(_song(), draft, "run-1", "", path, flagged=set())

    assert load(path).sections[0].lines[0].hebrew_sung == "..."


@pytest.mark.parametrize("version", [True, 1.0])
def test_format_version_must_be_the_integer(tmp_path: Path, version: object) -> None:
    path = _template(tmp_path)
    data = _data(path)
    data["format_version"] = version
    _save(path, data)

    assert _pointers(_problems(path)) == ["/format_version"]
