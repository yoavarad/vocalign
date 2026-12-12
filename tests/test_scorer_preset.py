"""ydk:entity:scorer/Preset and ydk:exception:scorer/PresetInvalid (S-scorer AC3)."""

import json

import pytest

from vocalign.errors import EXIT_INVALID_INPUT
from vocalign.scorer import Preset, PresetInvalid, load_preset
from vocalign.scorer.preset import preset_from_json, shipped_presets


def test_song_feel_numbers_match_scorer_spec() -> None:
    preset = load_preset("song-feel")
    assert preset == Preset(
        name="song-feel",
        min_rhyme_grade="plain",
        rhyme_penalty={"rich": 0, "plain": 0.5, "weak": 3, "none": 6},
        bend_penalty={
            "split": 1,
            "merge_next": 1,
            "pickup_add": 1.5,
            "pickup_drop": 1.5,
        },
        normal_clash_penalty=2,
        max_form_combinations=256,
        story_weight=4,
        story_floor_penalty=20,
        story_contradiction_limit=0.5,
        story_similarity_floor=0.65,
        naturalness_weight=0.5,
    )


def test_default_preset_is_song_feel() -> None:
    assert load_preset().name == "song-feel"


def test_every_shipped_preset_loads() -> None:
    assert "song-feel" in shipped_presets()
    for name in shipped_presets():
        assert load_preset(name).name == name


def test_unknown_preset_raises_preset_invalid_listing_song_feel() -> None:
    with pytest.raises(PresetInvalid) as info:
        load_preset("no-such-preset")
    exc = info.value
    assert exc.code == "PRESET_INVALID"
    assert exc.exit_code == EXIT_INVALID_INPUT
    assert exc.name == "no-such-preset"
    assert exc.available == ["song-feel"]
    assert exc.message.startswith("preset 'no-such-preset': unknown preset")
    assert "song-feel" in exc.message


def test_path_like_name_is_unknown_not_read() -> None:
    with pytest.raises(PresetInvalid):
        load_preset("../song-feel")


def _song_feel_data() -> dict[str, object]:
    return load_preset("song-feel").model_dump()


@pytest.mark.parametrize(
    ("change", "where"),
    [
        ({"rhyme_penalty": {"rich": 0, "plain": 0.5, "weak": 3}}, "rhyme_penalty"),
        ({"rhyme_penalty": {"rich": -1, "plain": 0.5, "weak": 3, "none": 6}}, "rich"),
        (
            {"bend_penalty": {"split": 1, "merge_next": 1, "pickup_add": 1}},
            "bend_penalty",
        ),
        ({"normal_clash_penalty": -2}, "normal_clash_penalty"),
        ({"max_form_combinations": 0}, "max_form_combinations"),
        ({"max_form_combinations": 4097}, "max_form_combinations"),
        ({"min_rhyme_grade": "none"}, "min_rhyme_grade"),
        ({"extra": 1}, "extra"),
        ({"story_weight": -1}, "story_weight"),
        ({"story_floor_penalty": -1}, "story_floor_penalty"),
        ({"story_contradiction_limit": 1.1}, "story_contradiction_limit"),
        ({"story_contradiction_limit": -0.1}, "story_contradiction_limit"),
        ({"story_similarity_floor": 1.1}, "story_similarity_floor"),
        ({"story_similarity_floor": -1.1}, "story_similarity_floor"),
        ({"naturalness_weight": -0.5}, "naturalness_weight"),
    ],
)
def test_malformed_preset_file_raises_first_broken_constraint(
    change: dict[str, object], where: str
) -> None:
    data = _song_feel_data() | change
    with pytest.raises(PresetInvalid) as info:
        preset_from_json("song-feel", json.dumps(data))
    assert info.value.name == "song-feel"
    assert where in info.value.reason
    assert "Value error" not in info.value.reason


def test_preset_file_name_must_match_its_id() -> None:
    data = _song_feel_data() | {"name": "other"}
    with pytest.raises(PresetInvalid) as info:
        preset_from_json("song-feel", json.dumps(data))
    assert "name" in info.value.reason


def test_preset_file_that_is_not_json_is_invalid() -> None:
    with pytest.raises(PresetInvalid):
        preset_from_json("song-feel", "{not json")
