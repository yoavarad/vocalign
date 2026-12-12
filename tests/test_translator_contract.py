"""Translator contract, registry, entities and seed formulas."""

from typing import Any

import pytest
from pydantic import ValidationError

from vocalign.errors import EXIT_INVALID_INPUT
from vocalign.song import Draft, Voice
from vocalign.translator import (
    DraftBatch,
    Effort,
    LineTarget,
    RepairNote,
    SectionRequest,
    TaggedDraft,
    UnknownTranslator,
    draft_seed,
    get_translator,
    register,
    registered_names,
    registry,
    repair_seed,
)


class Dummy:
    """Minimal translator for registry tests."""

    def __init__(self, name: str) -> None:
        """Store the name."""
        self._name = name

    @property
    def name(self) -> str:
        """Registry name."""
        return self._name

    def write_drafts(
        self, request: SectionRequest, count: int, base_seed: int
    ) -> DraftBatch:
        """Return an empty batch."""
        return DraftBatch(drafts=[], requested=count, unusable={})

    def repair_line(self, request: SectionRequest, seed: int) -> str | None:
        """Return no line."""
        return None


@pytest.fixture(autouse=True)
def clean_registry(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(registry, "_REGISTRY", {})


def _target(kw: dict[str, Any] | None = None) -> LineTarget:
    base: dict[str, Any] = {
        "line_id": "l1",
        "english": "hello there",
        "syllables": 4,
        "syllables_min": 3,
        "syllables_max": 5,
        "rhyme_group": None,
        "kept_text": [],
        "locked_hebrew": None,
    }
    return LineTarget.model_validate({**base, **(kw or {})})


def _request(kw: dict[str, Any] | None = None) -> SectionRequest:
    base: dict[str, Any] = {
        "song_title": "Song",
        "section_id": "v1",
        "section_name": "verse 1",
        "lines": [_target()],
        "voice": Voice(singer="female", addressee="male"),
        "register": "everyday",
        "context": [],
        "preset": "default",
        "repair": None,
    }
    return SectionRequest.model_validate({**base, **(kw or {})})


def test_registry_get_and_sorted_names() -> None:
    register(Dummy("zeta"))
    a = Dummy("alpha-1")
    register(a)
    assert get_translator("alpha-1") is a
    assert registered_names() == ["alpha-1", "zeta"]


def test_unknown_name_lists_registered_and_exit_2() -> None:
    register(Dummy("beta"))
    register(Dummy("alpha"))
    with pytest.raises(UnknownTranslator) as exc:
        get_translator("nope")
    assert "alpha, beta" in exc.value.message
    assert exc.value.exit_code == EXIT_INVALID_INPUT


@pytest.mark.parametrize("bad", ["", "A", "1a", "a_b", "a" * 31, "-a"])
def test_bad_names_rejected(bad: str) -> None:
    with pytest.raises(ValueError, match="invalid translator name"):
        register(Dummy(bad))


def test_good_name_boundary_30() -> None:
    register(Dummy("a" * 30))


def test_duplicate_name_rejected() -> None:
    register(Dummy("dup"))
    with pytest.raises(ValueError, match="already registered"):
        register(Dummy("dup"))


def test_effort_defaults_and_bounds() -> None:
    e = Effort()
    assert (e.drafts, e.repair_attempts, e.repair_examples, e.keep, e.seed) == (
        40,
        10,
        3,
        5,
        0,
    )
    Effort(drafts=1)
    Effort(drafts=400)
    for bad in (0, 401):
        with pytest.raises(ValidationError):
            Effort(drafts=bad)
    with pytest.raises(ValidationError):
        Effort(seed=-1)


def test_effort_frozen() -> None:
    with pytest.raises(ValidationError):
        Effort.__setattr__(Effort(), "drafts", 3)


def test_repair_note_bounds() -> None:
    ok = {"hebrew": "שלום", "reasons": ["one syllable too many."]}
    RepairNote(line_id="l1", failing=[ok] * 3)
    # Empty when every draft was unusable (ydk:req:translator/repair-round rule 5).
    RepairNote(line_id="l1", failing=[])
    with pytest.raises(ValidationError):
        RepairNote(line_id="l1", failing=[ok] * 4)


def test_section_request_needs_lines_and_locked_hebrew() -> None:
    with pytest.raises(ValidationError):
        _request({"lines": []})
    r = _request({"lines": [_target({"locked_hebrew": "שלום"})]})
    assert r.lines[0].locked_hebrew == "שלום"
    with pytest.raises(ValidationError):
        _request({"register": "loud"})
    with pytest.raises(ValidationError):
        _request({"unknown_field": 1})


def test_line_target_min_max_order() -> None:
    with pytest.raises(ValidationError):
        _target({"syllables_min": 6, "syllables_max": 5})


def test_draft_batch_tagged_and_unusable_reasons() -> None:
    d = TaggedDraft(index=0, seed=7, draft=Draft(format_version=1, lines={"l1": "x"}))
    b = DraftBatch(
        drafts=[d],
        requested=2,
        unusable={"cut_off": 1},
    )
    assert b.drafts[0].seed == 7
    with pytest.raises(ValidationError):
        DraftBatch(drafts=[], requested=1, unusable={"bogus": 1})
    with pytest.raises(ValidationError):
        DraftBatch(drafts=[], requested=1, unusable={"cut_off": -1})


def test_seed_formulas() -> None:
    assert draft_seed(5, 2, 3) == 5 + 20000 + 3
    assert repair_seed(5, 2, 4, 1) == 5 + 20000 + 1000 + 80 + 1


def test_seeds_do_not_collide_within_section() -> None:
    drafts = {draft_seed(0, 3, i) for i in range(400)}
    repairs = {repair_seed(0, 3, p, j) for p in range(449) for j in range(1, 11)}
    assert len(drafts) == 400
    assert len(repairs) == 449 * 10
    assert not drafts & repairs
    # and across adjacent sections
    other = {draft_seed(0, 4, i) for i in range(400)} | {
        repair_seed(0, 4, p, j) for p in range(449) for j in range(1, 11)
    }
    assert not (drafts | repairs) & other


def test_repair_attempts_fixed_at_10() -> None:
    with pytest.raises(ValidationError):
        Effort(repair_attempts=9)


def test_repair_examples_capped_at_3() -> None:
    with pytest.raises(ValidationError):
        Effort(repair_examples=4)
