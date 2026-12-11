import json
from pathlib import Path
from typing import Any

import pydantic
import pytest

from vocalign.errors import InputFileUnreadable
from vocalign.song import (
    Draft,
    DraftInvalid,
    Song,
    SongModelInvalid,
    load_draft,
    load_song,
)

S = chr(0x02C8)  # IPA primary stress mark
GERESH = chr(0x05F3)
GERSHAYIM = chr(0x05F4)
MAQAF = chr(0x05BE)
CYRILLIC_DE = chr(0x0434)
ARABIC_BEH = chr(0x0628)
FIXTURES = Path(__file__).parent / "fixtures" / "song"


def fixture(name: str) -> dict[str, Any]:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def write_json(path: Path, data: object) -> Path:
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def valid_song() -> Song:
    return load_song(FIXTURES / "valid.json")


def song_pointers(path: Path) -> list[str]:
    with pytest.raises(SongModelInvalid) as info:
        load_song(path)
    return [problem.pointer for problem in info.value.details]


def draft_pointers(tmp_path: Path, data: object) -> list[str]:
    path = write_json(tmp_path / "draft.json", data)
    with pytest.raises(DraftInvalid) as info:
        load_draft(path, valid_song())
    return [problem.pointer for problem in info.value.details]


def draft(lines: object) -> dict[str, Any]:
    return {"format_version": 1, "lines": lines}


# --- load_song ---------------------------------------------------------------


def test_load_song_valid_minimal() -> None:
    song = load_song(FIXTURES / "minimal.json")
    assert isinstance(song, Song)
    assert song.register == "everyday"
    assert song.pronunciation_overrides == ()
    with pytest.raises(pydantic.ValidationError):
        song.__setattr__("title", "other")


def test_load_song_accepts_str_path() -> None:
    song = load_song(str(FIXTURES / "minimal.json"))
    assert isinstance(song, Song)


def test_load_song_all_problems_listed(tmp_path: Path) -> None:
    path = write_json(tmp_path / "song.json", fixture("all_problems.json"))
    with pytest.raises(SongModelInvalid) as info:
        load_song(path)
    err = info.value
    assert len(err.details) == 3
    assert [p.pointer for p in err.details] == [
        "/sections/0/lines/1/id",
        "/sections/0/lines/0/rhyme_group",
        "/sections/0/lines/0/slots/0/bends/0",
    ]
    assert err.path == str(path)


def test_load_song_unknown_field(tmp_path: Path) -> None:
    data = fixture("minimal.json")
    data["sections"][0]["lines"][0]["slots"][0]["strenght"] = "strong"
    path = write_json(tmp_path / "song.json", data)
    assert "/sections/0/lines/0/slots/0/strenght" in song_pointers(path)


def test_load_song_lock_consistency(tmp_path: Path) -> None:
    data = fixture("minimal.json")
    data["sections"][0]["lines"][0]["lock"] = "hand_written"
    path = write_json(tmp_path / "song.json", data)
    assert "/sections/0/lines/0/locked_hebrew" in song_pointers(path)


def test_load_song_duplicate_override(tmp_path: Path) -> None:
    data = fixture("minimal.json")
    data["pronunciation_overrides"] = [
        {"word": "שלום", "forms": [f"ʃa.{S}lom"]},
        {"word": "שלום", "forms": [f"{S}ʃlom"]},
    ]
    path = write_json(tmp_path / "song.json", data)
    assert "/pronunciation_overrides/1" in song_pointers(path)


def test_load_song_missing_file(tmp_path: Path) -> None:
    with pytest.raises(InputFileUnreadable) as info:
        load_song(tmp_path / "missing.json")
    assert info.value.reason == "not found"


def test_load_song_not_utf8(tmp_path: Path) -> None:
    path = tmp_path / "song.json"
    path.write_bytes(b'{"title": "' + "שלום".encode("cp1255") + b'"}')
    with pytest.raises(InputFileUnreadable) as info:
        load_song(path)
    assert info.value.reason == "not UTF-8"


def test_load_song_accepts_utf8_bom(tmp_path: Path) -> None:
    path = tmp_path / "song.json"
    path.write_bytes(b"\xef\xbb\xbf" + (FIXTURES / "minimal.json").read_bytes())
    assert isinstance(load_song(path), Song)


def test_load_song_malformed_json(tmp_path: Path) -> None:
    path = tmp_path / "song.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(SongModelInvalid) as info:
        load_song(path)
    assert len(info.value.details) == 1


def test_load_song_duplicate_key(tmp_path: Path) -> None:
    text = json.dumps(fixture("minimal.json"), ensure_ascii=False)
    path = tmp_path / "song.json"
    path.write_text('{"title": "x", ' + text[1:], encoding="utf-8")
    with pytest.raises(SongModelInvalid) as info:
        load_song(path)
    problems = info.value.details
    assert "/title" in [p.pointer for p in problems]
    assert any("more than once" in p.message for p in problems)


# --- load_draft --------------------------------------------------------------


def test_load_draft_valid(tmp_path: Path) -> None:
    text = "שָׁלוֹם, עוֹלָם - מה?"
    path = write_json(tmp_path / "draft.json", draft({"v1-l1": text}))
    result = load_draft(path, valid_song())
    assert isinstance(result, Draft)
    assert result.format_version == 1
    assert dict(result.lines) == {"v1-l1": text}
    lines: Any = result.lines
    with pytest.raises(TypeError):
        lines["v1-l1"] = "שלום"
    with pytest.raises(pydantic.ValidationError):
        result.__setattr__("format_version", 2)


def test_load_draft_empty_lines_is_valid(tmp_path: Path) -> None:
    path = write_json(tmp_path / "draft.json", draft({}))
    result = load_draft(path, valid_song())
    assert len(result.lines) == 0


def test_load_draft_allows_geresh_gershayim_maqaf_digits(tmp_path: Path) -> None:
    text = f"צ{GERESH}יפס צה{GERSHAYIM}ל בית{MAQAF}ספר 12!"
    path = write_json(tmp_path / "draft.json", draft({"v1-l1": text}))
    result = load_draft(path, valid_song())
    assert result.lines["v1-l1"] == text


def test_load_draft_unknown_line_id(tmp_path: Path) -> None:
    assert draft_pointers(tmp_path, draft({"no-such-line": "שלום"})) == [
        "/lines/no-such-line"
    ]


def test_load_draft_locked_line(tmp_path: Path) -> None:
    pointers = draft_pointers(tmp_path, draft({"v1-l2": "שלום", "c-l1": "עולם"}))
    assert len(pointers) == 2
    assert set(pointers) == {"/lines/v1-l2", "/lines/c-l1"}


@pytest.mark.parametrize("text", ["", "   "])
def test_load_draft_empty_text(tmp_path: Path, text: str) -> None:
    assert draft_pointers(tmp_path, draft({"v1-l1": text})) == ["/lines/v1-l1"]


@pytest.mark.parametrize("separator", ["\n", "\r", chr(0x2028), chr(0x85)])
def test_load_draft_newline(tmp_path: Path, separator: str) -> None:
    text = f"שלום{separator}עולם"
    assert draft_pointers(tmp_path, draft({"v1-l1": text})) == ["/lines/v1-l1"]


def test_load_draft_latin(tmp_path: Path) -> None:
    assert draft_pointers(tmp_path, draft({"v1-l1": "שלום abc"})) == ["/lines/v1-l1"]


@pytest.mark.parametrize("letter", [CYRILLIC_DE, ARABIC_BEH])
def test_load_draft_other_script_letters(tmp_path: Path, letter: str) -> None:
    text = f"שלום {letter}"
    assert draft_pointers(tmp_path, draft({"v1-l1": text})) == ["/lines/v1-l1"]


def test_load_draft_all_problems_listed(tmp_path: Path) -> None:
    song_data = fixture("valid.json")
    chorus_line = song_data["sections"][1]["lines"][0]
    chorus_line["lock"] = "none"
    del chorus_line["locked_hebrew"]
    song = load_song(write_json(tmp_path / "song.json", song_data))
    lines = {"no-such-line": "שלום", "v1-l2": "עולם", "v1-l1": "", "c-l1": "שלום abc"}
    path = write_json(tmp_path / "draft.json", draft(lines))
    with pytest.raises(DraftInvalid) as info:
        load_draft(path, song)
    pointers = [problem.pointer for problem in info.value.details]
    assert len(pointers) == 4
    assert set(pointers) == {
        "/lines/no-such-line",
        "/lines/v1-l2",
        "/lines/v1-l1",
        "/lines/c-l1",
    }


def test_load_draft_bad_format_version(tmp_path: Path) -> None:
    data = {"format_version": 2, "lines": {}}
    assert draft_pointers(tmp_path, data) == ["/format_version"]


def test_load_draft_unknown_field(tmp_path: Path) -> None:
    data = {"format_version": 1, "lines": {}, "x": 1}
    assert draft_pointers(tmp_path, data) == ["/x"]


def test_load_draft_lines_not_object(tmp_path: Path) -> None:
    pointers = draft_pointers(tmp_path, draft([]))
    assert pointers
    assert all(p.startswith("/lines") for p in pointers)


def test_load_draft_value_not_string(tmp_path: Path) -> None:
    assert "/lines/v1-l1" in draft_pointers(tmp_path, draft({"v1-l1": 5}))


def test_load_draft_missing_file(tmp_path: Path) -> None:
    with pytest.raises(InputFileUnreadable) as info:
        load_draft(tmp_path / "missing.json", valid_song())
    assert info.value.reason == "not found"


def test_load_draft_not_utf8(tmp_path: Path) -> None:
    path = tmp_path / "draft.json"
    path.write_bytes(b'{"lines": {"v1-l1": "' + "שלום".encode("cp1255") + b'"}}')
    with pytest.raises(InputFileUnreadable) as info:
        load_draft(path, valid_song())
    assert info.value.reason == "not UTF-8"


def test_load_draft_accepts_utf8_bom(tmp_path: Path) -> None:
    path = tmp_path / "draft.json"
    text = json.dumps(draft({"v1-l1": "שלום"}), ensure_ascii=False)
    path.write_bytes(b"\xef\xbb\xbf" + text.encode("utf-8"))
    result = load_draft(path, valid_song())
    assert isinstance(result, Draft)
    assert dict(result.lines) == {"v1-l1": "שלום"}


def test_load_draft_malformed_json(tmp_path: Path) -> None:
    path = tmp_path / "draft.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(DraftInvalid) as info:
        load_draft(path, valid_song())
    assert len(info.value.details) == 1


def test_load_draft_duplicate_key(tmp_path: Path) -> None:
    path = tmp_path / "draft.json"
    path.write_text(
        '{"format_version": 1, "lines": {"v1-l1": "שלום", "v1-l1": "עולם"}}',
        encoding="utf-8",
    )
    with pytest.raises(DraftInvalid) as info:
        load_draft(path, valid_song())
    problems = info.value.details
    assert [p.pointer for p in problems] == ["/lines/v1-l1"]
    assert "more than once" in problems[0].message


def test_draft_invalid_render(tmp_path: Path) -> None:
    path = write_json(tmp_path / "draft.json", draft({"v1-l1": "abc"}))
    with pytest.raises(DraftInvalid) as info:
        load_draft(path, valid_song())
    err = info.value
    assert err.code == "DRAFT_INVALID"
    assert err.exit_code == 2
    assert err.path == str(path)
    assert err.message.startswith(f"{path}: ")
    assert "problem(s) in the draft" in err.message
    assert err.problems == [f"{p.pointer}: {p.message}" for p in err.details]
    rendered = err.render().splitlines()
    assert any(line.startswith("  /lines/v1-l1: ") for line in rendered)
