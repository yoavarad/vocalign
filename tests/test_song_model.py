import copy
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pydantic
import pytest

from vocalign.errors import VocalignError
from vocalign.song import (
    KeptText,
    Line,
    Note,
    PronunciationOverride,
    Section,
    Slot,
    Song,
    SongModelInvalid,
    Voice,
    find_override,
    parse_song,
)

S = chr(0x02C8)  # IPA primary stress mark
GERESH = chr(0x05F3)
NEWLINE = chr(0x0A)
FIXTURES = Path(__file__).parent / "fixtures" / "song"


def fixture(name: str) -> dict[str, Any]:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def pointers(data: object) -> list[str]:
    with pytest.raises(SongModelInvalid) as info:
        parse_song(data)
    return [problem.pointer for problem in info.value.details]


def broken(change: Callable[[dict[str, Any]], None]) -> list[str]:
    """Apply one change to the valid fixture and return the problem pointers."""
    data = copy.deepcopy(fixture("valid.json"))
    change(data)
    return pointers(data)


LINE1 = "/sections/0/lines/0"
LINE2 = "/sections/0/lines/1"


def line1(data: dict[str, Any]) -> dict[str, Any]:
    return data["sections"][0]["lines"][0]


def line2(data: dict[str, Any]) -> dict[str, Any]:
    return data["sections"][0]["lines"][1]


# --- AC1: valid fixtures parse into frozen objects ---------------------------


def test_valid_minimal_fills_defaults() -> None:
    song = parse_song(fixture("minimal.json"))
    assert isinstance(song, Song)
    assert song.register == "everyday"
    assert song.pronunciation_overrides == ()
    line = song.sections[0].lines[0]
    assert song.sections[0].voice is None
    assert (line.rhyme_group, line.kept_text, line.lock, line.locked_hebrew) == (
        None,
        (),
        "none",
        None,
    )
    assert line.slots[0].bends == ()


def test_valid_full_fixture_parses_every_entity() -> None:
    song = parse_song(fixture("valid.json"))
    section = song.sections[0]
    line = section.lines[0]
    slot = line.slots[0]
    assert isinstance(song.voice, Voice)
    assert isinstance(section, Section)
    assert isinstance(line, Line)
    assert isinstance(slot, Slot)
    assert isinstance(slot.notes[0], Note)
    assert isinstance(line.kept_text[0], KeptText)
    assert isinstance(song.pronunciation_overrides[0], PronunciationOverride)
    assert song.register == "poetic"
    assert song.sections[1].voice == Voice(singer="no_preference", addressee="male")
    assert slot.bends == ("pickup_add", "pickup_drop")
    assert song.sections[1].lines[0].slots[0].notes[0].length == 1.0


def test_song_objects_are_frozen() -> None:
    song = parse_song(fixture("valid.json"))
    with pytest.raises(pydantic.ValidationError):
        song.__setattr__("title", "other")
    with pytest.raises(pydantic.ValidationError):
        song.sections[0].lines[0].slots[0].__setattr__("strength", "weak")
    assert isinstance(song.sections, tuple)
    assert isinstance(song.sections[0].lines[0].slots, tuple)


# --- AC2: structure problems --------------------------------------------------


def test_unknown_field_is_reported_with_its_pointer() -> None:
    def typo(data: dict[str, Any]) -> None:
        line1(data)["slots"][0]["strenght"] = "weak"

    assert broken(typo) == [f"{LINE1}/slots/0/strenght"]


def test_missing_field_wrong_type_and_bad_enum_are_all_reported() -> None:
    def change(data: dict[str, Any]) -> None:
        del data["title"]
        line1(data)["slots"][0]["notes"][0]["pitch"] = "60"
        data["voice"]["singer"] = "robot"

    assert sorted(broken(change)) == sorted(
        [
            "/title",
            "/voice/singer",
            f"{LINE1}/slots/0/notes/0/pitch",
        ]
    )


def test_value_out_of_range_is_reported() -> None:
    def change(data: dict[str, Any]) -> None:
        line1(data)["slots"][0]["notes"][0]["pitch"] = 128
        line1(data)["slots"][0]["notes"][0]["length"] = 0
        line1(data)["id"] = "Bad Id"

    assert sorted(broken(change)) == sorted(
        [
            f"{LINE1}/id",
            f"{LINE1}/slots/0/notes/0/pitch",
            f"{LINE1}/slots/0/notes/0/length",
        ]
    )


def test_not_an_object_is_reported_at_the_root() -> None:
    assert pointers([]) == [""]


def test_format_version_other_than_1_is_rejected() -> None:
    def change(data: dict[str, Any]) -> None:
        data["format_version"] = 2

    assert broken(change) == ["/format_version"]


def test_empty_notes_are_rejected() -> None:
    def change(data: dict[str, Any]) -> None:
        line1(data)["slots"][0]["notes"] = []

    assert broken(change) == [f"{LINE1}/slots/0/notes"]


# --- AC2: model-validity rules -------------------------------------------------


def test_duplicate_line_id_points_at_the_second_line() -> None:
    def change(data: dict[str, Any]) -> None:
        line2(data)["id"] = "v1-l1"
        data["pronunciation_overrides"][1]["line_id"] = "v1-l1"

    assert broken(change) == [f"{LINE2}/id"]


def test_duplicate_line_id_across_sections() -> None:
    def change(data: dict[str, Any]) -> None:
        data["sections"][1]["lines"][0]["id"] = "v1-l1"

    assert broken(change) == ["/sections/1/lines/0/id"]


def test_duplicate_section_id() -> None:
    def change(data: dict[str, Any]) -> None:
        data["sections"][1]["id"] = "verse-1"

    assert broken(change) == ["/sections/1/id"]


def test_first_slot_must_start_a_phrase() -> None:
    def change(data: dict[str, Any]) -> None:
        line1(data)["slots"][0]["phrase_start"] = False
        line1(data)["slots"][0]["bends"] = []
        line1(data)["slots"][1]["bends"] = []

    assert broken(change) == [f"{LINE1}/slots/0/phrase_start"]


def test_rhyme_group_used_by_one_line_of_its_section() -> None:
    def change(data: dict[str, Any]) -> None:
        line2(data)["rhyme_group"] = "B"

    assert broken(change) == [f"{LINE1}/rhyme_group", f"{LINE2}/rhyme_group"]


def test_rhyme_group_is_scoped_to_the_section() -> None:
    def change(data: dict[str, Any]) -> None:
        line2(data)["rhyme_group"] = None
        data["sections"][1]["lines"][0]["rhyme_group"] = "A"

    assert broken(change) == [
        f"{LINE1}/rhyme_group",
        "/sections/1/lines/0/rhyme_group",
    ]


def test_lock_without_locked_hebrew() -> None:
    def change(data: dict[str, Any]) -> None:
        del line2(data)["locked_hebrew"]

    assert broken(change) == [f"{LINE2}/locked_hebrew"]


def test_lock_with_blank_locked_hebrew() -> None:
    def change(data: dict[str, Any]) -> None:
        line2(data)["locked_hebrew"] = "  "

    assert broken(change) == [f"{LINE2}/locked_hebrew"]


def test_locked_hebrew_without_lock() -> None:
    def change(data: dict[str, Any]) -> None:
        line2(data)["lock"] = "none"

    assert broken(change) == [f"{LINE2}/locked_hebrew"]


@pytest.mark.parametrize("text", ["שלום" + NEWLINE + "יום", "שלום day", "שלום Привет"])
def test_locked_hebrew_breaks_draft_text_rules(text: str) -> None:
    def change(data: dict[str, Any]) -> None:
        line2(data)["locked_hebrew"] = text

    assert broken(change) == [f"{LINE2}/locked_hebrew"]


def test_locked_hebrew_allows_marks_punctuation_geresh_and_gershayim() -> None:
    data = fixture("valid.json")
    line2(data)["locked_hebrew"] = f"צ{GERESH}יפס, צה״ל! שָׁלוֹם-יום?"
    parse_song(data)


def test_kept_text_outside_its_line() -> None:
    def change(data: dict[str, Any]) -> None:
        line1(data)["kept_text"][0]["first_slot"] = 2
        line1(data)["kept_text"][0]["slot_count"] = 2

    assert broken(change) == [f"{LINE1}/kept_text/0"]


def test_kept_text_ranges_overlap() -> None:
    def change(data: dict[str, Any]) -> None:
        line1(data)["kept_text"].append(
            {"english": "oh the", "hebrew": "או אה", "first_slot": 0, "slot_count": 2}
        )

    assert broken(change) == [f"{LINE1}/kept_text/1"]


def test_kept_text_hebrew_must_be_hebrew_letters() -> None:
    def change(data: dict[str, Any]) -> None:
        line1(data)["kept_text"][0]["hebrew"] = "oh"

    assert broken(change) == [f"{LINE1}/kept_text/0/hebrew"]


def test_notes_must_be_ordered_by_onset() -> None:
    def change(data: dict[str, Any]) -> None:
        line1(data)["slots"][2]["notes"][1]["onset"] = 0.7

    assert broken(change) == [f"{LINE1}/slots/2/notes"]


# --- AC2: bend-kinds placement ---------------------------------------------


def test_bend_kind_listed_twice() -> None:
    def change(data: dict[str, Any]) -> None:
        line2(data)["slots"][1]["bends"] = ["split", "split"]

    assert broken(change) == [f"{LINE2}/slots/1/bends/1"]


def test_split_needs_exactly_one_note() -> None:
    def change(data: dict[str, Any]) -> None:
        line1(data)["slots"][2]["bends"] = ["split"]

    assert broken(change) == [f"{LINE1}/slots/2/bends/0"]


def test_merge_next_with_different_pitch() -> None:
    def change(data: dict[str, Any]) -> None:
        line1(data)["slots"][2]["notes"][0]["pitch"] = 63

    assert broken(change) == [f"{LINE1}/slots/1/bends/1"]


def test_merge_next_on_last_slot_of_line() -> None:
    def change(data: dict[str, Any]) -> None:
        line1(data)["slots"][2]["bends"] = ["merge_next"]

    assert broken(change) == [f"{LINE1}/slots/2/bends/0"]


def test_merge_next_before_a_phrase_start() -> None:
    def change(data: dict[str, Any]) -> None:
        line1(data)["slots"][2]["phrase_start"] = True

    assert broken(change) == [f"{LINE1}/slots/1/bends/1"]


def test_merge_next_compares_last_note_with_first_note_of_next() -> None:
    data = fixture("valid.json")
    line1(data)["slots"][1]["notes"] = [
        {"pitch": 50, "onset": 0.4, "length": 0.2},
        {"pitch": 62, "onset": 0.6, "length": 0.2},
    ]
    parse_song(data)


def test_pickup_add_needs_phrase_start() -> None:
    def change(data: dict[str, Any]) -> None:
        line2(data)["slots"][0]["bends"] = ["pickup_add"]

    assert broken(change) == [f"{LINE2}/slots/0/bends/0"]


def test_pickup_drop_needs_a_weak_slot() -> None:
    def change(data: dict[str, Any]) -> None:
        data["sections"][1]["lines"][0]["slots"][0]["bends"] = ["pickup_drop"]

    assert broken(change) == ["/sections/1/lines/0/slots/0/bends/0"]


def test_pickup_drop_on_weak_slot_away_from_a_phrase_start() -> None:
    def change(data: dict[str, Any]) -> None:
        line2(data)["slots"][0]["strength"] = "weak"
        line2(data)["slots"][0]["bends"] = ["pickup_drop"]

    assert broken(change) == [f"{LINE2}/slots/0/bends/0"]


def test_pickup_drop_after_a_phrase_start_that_is_not_weak() -> None:
    def change(data: dict[str, Any]) -> None:
        line1(data)["slots"][0]["strength"] = "normal"
        line1(data)["slots"][0]["bends"] = ["pickup_add"]

    assert broken(change) == [f"{LINE1}/slots/1/bends/0"]


# --- AC3: overrides -------------------------------------------------------------


def test_duplicate_song_wide_override() -> None:
    def change(data: dict[str, Any]) -> None:
        data["pronunciation_overrides"][1]["line_id"] = None

    assert broken(change) == ["/pronunciation_overrides/1"]


def test_duplicate_line_scoped_override() -> None:
    def change(data: dict[str, Any]) -> None:
        data["pronunciation_overrides"].append(
            {"word": "שלום", "line_id": "v1-l2", "forms": [f"{S}ʃlom"]}
        )

    assert broken(change) == ["/pronunciation_overrides/2"]


def test_override_line_id_must_name_a_line() -> None:
    def change(data: dict[str, Any]) -> None:
        data["pronunciation_overrides"][1]["line_id"] = "no-such-line"

    assert broken(change) == ["/pronunciation_overrides/1/line_id"]


@pytest.mark.parametrize(
    "form", ["ʃa.lom", f"{S}ʃa.{S}lom", f"ʃ.{S}lom", f"ʃa..{S}lom", f"ʃa{S}lom"]
)
def test_override_form_breaks_notation(form: str) -> None:
    def change(data: dict[str, Any]) -> None:
        data["pronunciation_overrides"][0]["forms"] = [form]

    assert broken(change) == ["/pronunciation_overrides/0/forms/0"]


def test_override_forms_must_be_distinct() -> None:
    def change(data: dict[str, Any]) -> None:
        data["pronunciation_overrides"][0]["forms"] = [f"ʃa.{S}lom", f"ʃa.{S}lom"]

    assert broken(change) == ["/pronunciation_overrides/0/forms/1"]


def test_override_word_must_be_plain_hebrew_letters() -> None:
    def change(data: dict[str, Any]) -> None:
        data["pronunciation_overrides"][0]["word"] = "שָׁלוֹם"

    assert broken(change) == ["/pronunciation_overrides/0/word"]


def test_find_override_prefers_line_scoped_over_song_wide() -> None:
    song = parse_song(fixture("valid.json"))
    overrides = song.pronunciation_overrides
    line_scoped = find_override(overrides, "שלום", "v1-l2")
    song_wide = find_override(overrides, "שלום", "v1-l1")
    assert line_scoped is not None
    assert line_scoped.forms == (f"ʃa.{S}lo.em",)
    assert song_wide is not None
    assert song_wide.forms == (f"ʃa.{S}lom", f"{S}ʃlom")
    assert find_override(overrides, "שלום", None) == song_wide
    assert find_override(overrides, "יום", "v1-l2") is None


def test_find_override_line_scoped_only_applies_to_its_line() -> None:
    data = fixture("valid.json")
    del data["pronunciation_overrides"][0]
    overrides = parse_song(data).pronunciation_overrides
    assert find_override(overrides, "שלום", "v1-l1") is None
    assert find_override(overrides, "שלום", "v1-l2") == overrides[0]


# --- all problems at once ---------------------------------------------------------


def test_all_problems_listed_with_pointers() -> None:
    with pytest.raises(SongModelInvalid) as info:
        parse_song(fixture("all_problems.json"))
    err = info.value
    assert [(p.pointer, p.message) for p in err.details] == [
        (
            "/sections/0/lines/1/id",
            "line id 'v1-l1' is already used by /sections/0/lines/0.",
        ),
        (
            "/sections/0/lines/0/rhyme_group",
            "rhyme group 'A' is used by only one line of section 'verse-1'.",
        ),
        (
            "/sections/0/lines/0/slots/0/bends/0",
            "merge_next needs the next slot to start on the same pitch.",
        ),
    ]
    assert isinstance(err, VocalignError)
    assert err.code == "SONG_MODEL_INVALID"
    assert err.exit_code == 2
    assert err.message == "song model: 3 problem(s) in the song model"
    assert err.problems == [f"{p.pointer}: {p.message}" for p in err.details]


def test_path_names_the_file_in_the_message() -> None:
    with pytest.raises(SongModelInvalid) as info:
        parse_song(fixture("all_problems.json"), path="songs/x.json")
    assert info.value.path == "songs/x.json"
    assert info.value.message.startswith("songs/x.json: 3 problem(s)")


def test_out_of_range_kept_text_does_not_cause_false_overlap() -> None:
    def change(data: dict[str, Any]) -> None:
        line1(data)["kept_text"] = [
            {"english": "x", "hebrew": "או", "first_slot": 2, "slot_count": 5},
            {"english": "day", "hebrew": "יום", "first_slot": 2, "slot_count": 1},
        ]

    assert broken(change) == [f"{LINE1}/kept_text/0"]


def test_infinite_note_length_is_rejected() -> None:
    def change(data: dict[str, Any]) -> None:
        line1(data)["slots"][0]["notes"][0]["length"] = float("inf")

    assert broken(change) == [f"{LINE1}/slots/0/notes/0/length"]


def test_structure_and_cross_field_problems_are_reported_together() -> None:
    def change(data: dict[str, Any]) -> None:
        line1(data)["slots"][0]["notes"][0]["pitch"] = "60"
        line2(data)["id"] = "v1-l1"
        data["pronunciation_overrides"][1]["line_id"] = "v1-l1"

    assert broken(change) == [
        f"{LINE1}/slots/0/notes/0/pitch",
        f"{LINE2}/id",
    ]


def test_cross_field_checks_skip_values_with_the_wrong_type() -> None:
    def change(data: dict[str, Any]) -> None:
        line1(data)["slots"] = "not a list"
        data["sections"][1]["lines"][0]["id"] = 7
        data["pronunciation_overrides"][0]["forms"] = 3

    assert broken(change) == [
        f"{LINE1}/slots",
        "/sections/1/lines/0/id",
        "/pronunciation_overrides/0/forms",
    ]


def test_unhashable_values_do_not_crash_cross_field_checks() -> None:
    def change(data: dict[str, Any]) -> None:
        line1(data)["id"] = ["v1-l1"]
        line1(data)["rhyme_group"] = {"label": "A"}

    assert broken(change) == [f"{LINE1}/id", f"{LINE1}/rhyme_group"]


def test_merge_next_before_a_null_slot_is_not_called_last_in_line() -> None:
    def change(data: dict[str, Any]) -> None:
        line1(data)["slots"][2] = None

    assert broken(change) == [f"{LINE1}/slots/2"]
