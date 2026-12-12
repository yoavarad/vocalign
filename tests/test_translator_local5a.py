"""ydk:test:translator/local5a.unit: the local translator 5a on a stub LocalModel.

Prompt building and output parsing are real; only the model is stubbed.
All text is invented. Hebrew is written with escapes (ruff RUF001).
"""

from collections.abc import Callable
from typing import Any, Self

import pytest

from vocalign.models import GeneratedText, ModelSettings, Sampling
from vocalign.song import Voice
from vocalign.translator import (
    FailingCandidate,
    LineTarget,
    RepairNote,
    SectionRequest,
    get_translator,
    register,
    registry,
)
from vocalign.translator.local5a import (
    LOCKED_MARK,
    REGISTER_WORDS,
    VOICE_WORDS,
    Local5a,
)

# Invented Hebrew words (shalom, layla, bayit, or, gan, yam, tov, kol).
SHALOM = "שלום"
LAYLA = "לילה"
BAYIT = "בית"
OR = "אור"
GAN = "גן"
YAM = "ים"
TOV = "טוב"
KOL = "קול"
# SHALOM with vowel marks (shin dot, qamats, holam).
SHALOM_POINTED = "שָׁלוֹם"


class StubModel:
    """Canned outputs; records every prompt and sampling setting."""

    def __init__(
        self,
        outputs: list[GeneratedText] | None = None,
        by_seed: Callable[[int], GeneratedText] | None = None,
    ) -> None:
        """Serve outputs in order, or compute one from the seed."""
        self._outputs = list(outputs or [])
        self._by_seed = by_seed
        self.prompts: list[str] = []
        self.samplings: list[Sampling] = []

    @classmethod
    def load(cls, settings: ModelSettings) -> Self:
        """Unused."""
        raise NotImplementedError

    def generate(self, prompt: str, sampling: Sampling) -> GeneratedText:
        """Record the call and return the next canned output."""
        self.prompts.append(prompt)
        self.samplings.append(sampling)
        if self._by_seed is not None:
            return self._by_seed(sampling.seed)
        return self._outputs.pop(0)

    def token_logprobs(self, text: str) -> list[float]:
        """Unused."""
        raise NotImplementedError

    def describe(self) -> dict[str, str | int]:
        """Unused."""
        return {}


def out(text: str, cut_off: bool = False) -> GeneratedText:
    return GeneratedText(text, cut_off)


def target(line_id: str, english: str, **kw: object) -> LineTarget:
    base: dict[str, Any] = {
        "line_id": line_id,
        "english": english,
        "syllables": 8,
        "syllables_min": 7,
        "syllables_max": 9,
        "rhyme_group": None,
        "kept_text": [],
        "locked_hebrew": None,
    }
    return LineTarget.model_validate({**base, **kw})


def request(lines: list[LineTarget], **kw: object) -> SectionRequest:
    base: dict[str, Any] = {
        "song_title": "Invented Song",
        "section_id": "v1",
        "section_name": "verse 1",
        "lines": lines,
        "voice": Voice(singer="female", addressee="male"),
        "register": "poetic",
        "context": ["The bells ring out across the town"],
        "preset": "song feel",
        "repair": None,
    }
    return SectionRequest.model_validate({**base, **kw})


def fixture_section() -> SectionRequest:
    """Four lines: line 2 locked, lines 1 and 3 in rhyme group A, kept text in 1."""
    return request(
        [
            target(
                "l1", "Walking slowly down the road", rhyme_group="A", kept_text=[GAN]
            ),
            target("l2", "Every window shining bright", locked_hebrew=f"{OR} {TOV}"),
            target(
                "l3",
                "Carry home a heavy load",
                syllables=6,
                syllables_min=5,
                syllables_max=7,
                rhyme_group="A",
            ),
            target("l4", "Singing softly through the night"),
        ]
    )


def eight_lines() -> SectionRequest:
    return request([target(f"l{i}", f"Invented line number {i}") for i in range(1, 9)])


def eight_output(lines: dict[int, str] | None = None, count: int = 8) -> str:
    words = [SHALOM, LAYLA, BAYIT, OR, GAN, YAM, TOV, KOL]
    texts = {i: f"{words[i - 1]} {words[i % 8]}" for i in range(1, count + 1)}
    texts.update(lines or {})
    return "\n".join(f"{i}. {text}" for i, text in sorted(texts.items()))


@pytest.fixture(autouse=True)
def clean_registry(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(registry, "_REGISTRY", {})


def test_name_and_registry() -> None:
    translator = Local5a(StubModel())
    register(translator)
    assert translator.name == "local-5a"
    assert get_translator("local-5a") is translator


def test_prompt_contents() -> None:
    model = StubModel([out(f"1. {SHALOM}\n3. {LAYLA}\n4. {BAYIT}")])
    Local5a(model).write_drafts(fixture_section(), 1, 0)
    (prompt,) = model.prompts
    assert prompt.startswith("[INST] ")
    assert prompt.endswith(" [/INST]\n")
    for english in (
        "1. Walking slowly down the road",
        "3. Carry home a heavy load",
        "4. Singing softly through the night",
        "2. Every window shining bright",
    ):
        assert english in prompt
    assert "8 (7-9)" in prompt
    assert "6 (5-7)" in prompt
    assert prompt.count(": A") == 2
    assert GAN in prompt
    assert f"{LOCKED_MARK}: {OR} {TOV}" in prompt
    assert VOICE_WORDS["female"] in prompt
    assert VOICE_WORDS["male"] in prompt
    assert REGISTER_WORDS["poetic"] in prompt
    assert "The bells ring out across the town" in prompt
    assert "1, 3, 4" in prompt


def test_parse_ok() -> None:
    text = (
        f"1. {SHALOM_POINTED} {LAYLA},\n"
        f"3) {BAYIT} {OR}\n"
        f"(4) {GAN} {YAM}.\n"
        "\n"
        "5. trailing notes the model added"
    )
    batch = Local5a(StubModel([out(text)])).write_drafts(fixture_section(), 1, 7)
    (tagged,) = batch.drafts
    assert (tagged.index, tagged.seed) == (0, 7)
    assert dict(tagged.draft.lines) == {
        "l1": f"{SHALOM} {LAYLA},",
        "l3": f"{BAYIT} {OR}",
        "l4": f"{GAN} {YAM}.",
    }
    assert batch.requested == 1
    assert sum(batch.unusable.values()) == 0


def test_unusable() -> None:
    outputs = [
        out(eight_output(count=7)),
        out(eight_output({3: f"{SHALOM} hello"})),
        out(eight_output({5: " . "})),
        out(eight_output(), cut_off=True),
    ]
    batch = Local5a(StubModel(outputs)).write_drafts(eight_lines(), 4, 0)
    assert batch.drafts == ()
    assert batch.requested == 4
    assert dict(batch.unusable) == {
        "wrong_line_count": 1,
        "latin_letters": 1,
        "empty_line": 1,
        "cut_off": 1,
    }


def test_first_reason_counts() -> None:
    # Too few lines, Latin letters and cut off: counted once, as wrong_line_count.
    text = eight_output({2: "word"}, count=6)
    batch = Local5a(StubModel([out(text, cut_off=True)])).write_drafts(
        eight_lines(), 1, 0
    )
    assert dict(batch.unusable)["wrong_line_count"] == 1
    assert sum(batch.unusable.values()) == 1


def test_wrong_numbers_and_extra_lines() -> None:
    outputs = [
        out(eight_output() + f"\n9. {SHALOM}"),
        out(eight_output().replace("8. ", "9. ")),
        out(eight_output().replace("4. ", "")),
    ]
    batch = Local5a(StubModel(outputs)).write_drafts(eight_lines(), 3, 0)
    assert dict(batch.unusable)["wrong_line_count"] == 3


def test_locked_line_written_is_wrong_count() -> None:
    text = f"1. {SHALOM}\n2. {OR} {TOV}\n3. {LAYLA}\n4. {BAYIT}"
    batch = Local5a(StubModel([out(text)])).write_drafts(fixture_section(), 1, 0)
    assert dict(batch.unusable)["wrong_line_count"] == 1


def test_seeds_and_sampling() -> None:
    model = StubModel(by_seed=lambda seed: out(f"1. {SHALOM}\n3. {LAYLA}\n4. {BAYIT}"))
    batch = Local5a(model).write_drafts(fixture_section(), 3, 1000)
    assert [s.seed for s in model.samplings] == [1000, 1001, 1002]
    assert [(t.index, t.seed) for t in batch.drafts] == [
        (0, 1000),
        (1, 1001),
        (2, 1002),
    ]
    first = model.samplings[0]
    assert (first.temperature, first.top_p, first.top_k, first.min_p) == (
        0.8,
        0.95,
        40,
        0.05,
    )
    assert first.max_tokens == 48 * 3


def test_same_seed_same_text() -> None:
    words = [SHALOM, LAYLA, BAYIT, OR, GAN, YAM, TOV, KOL]

    def by_seed(seed: int) -> GeneratedText:
        return out(f"1. {words[seed % 8]}\n3. {words[(seed + 1) % 8]}\n4. {TOV}")

    first = Local5a(StubModel(by_seed=by_seed)).write_drafts(fixture_section(), 2, 5)
    second = Local5a(StubModel(by_seed=by_seed)).write_drafts(fixture_section(), 2, 5)
    assert [t.draft for t in first.drafts] == [t.draft for t in second.drafts]
    assert first.drafts[0].draft != first.drafts[1].draft


def repair_request() -> SectionRequest:
    note = RepairNote(
        line_id="l3",
        failing=(
            FailingCandidate(
                hebrew=f"{SHALOM} {LAYLA}", reasons=("2 syllables too many",)
            ),
            FailingCandidate(
                hebrew=f"{BAYIT} {OR}",
                reasons=("missing kept text", "a word crosses a phrase boundary"),
            ),
            FailingCandidate(
                hebrew=f"{YAM} {KOL}", reasons=("strong stress clash on one word",)
            ),
        ),
    )
    return fixture_section().model_copy(update={"repair": note})


def test_repair_prompt() -> None:
    model = StubModel([out(f"{GAN} {TOV}")])
    line = Local5a(model).repair_line(repair_request(), 4242)
    assert line == f"{GAN} {TOV}"
    (prompt,) = model.prompts
    assert prompt.startswith("[INST] ")
    for text in (
        f"{SHALOM} {LAYLA}",
        "2 syllables too many",
        f"{BAYIT} {OR}",
        "missing kept text",
        "a word crosses a phrase boundary",
        f"{YAM} {KOL}",
        "strong stress clash on one word",
        "Carry home a heavy load",
        "6 (5-7)",
    ):
        assert text in prompt
    # That line only: no other line's target, and the ask names line 3.
    assert "8 (7-9)" not in prompt
    assert "3" in prompt.removesuffix(" [/INST]\n").rsplit("\n", 1)[-1]
    (sampling,) = model.samplings
    assert (sampling.seed, sampling.max_tokens, sampling.temperature) == (4242, 48, 0.8)


@pytest.mark.parametrize(
    ("text", "cut_off", "expected"),
    [
        (f"{SHALOM_POINTED} {LAYLA}\n{BAYIT}", False, f"{SHALOM} {LAYLA}"),
        (f"1. {GAN} {YAM}", False, f"{GAN} {YAM}"),
        (f"{SHALOM} hello", False, None),
        ("", False, None),
        (" . ", False, None),
        ("only english", False, None),
        (f"{SHALOM} {LAYLA}", True, None),
        (f"{SHALOM} {LAYLA}\n{BAYIT}", True, f"{SHALOM} {LAYLA}"),
    ],
)
def test_repair_usable(text: str, cut_off: bool, expected: str | None) -> None:
    model = StubModel([out(text, cut_off)])
    assert Local5a(model).repair_line(repair_request(), 1) == expected


def test_repair_without_note_raises() -> None:
    with pytest.raises(ValueError, match="repair note"):
        Local5a(StubModel()).repair_line(fixture_section(), 1)


def test_all_locked_writes_nothing() -> None:
    section = request([target("l1", "A fixed line", locked_hebrew=SHALOM)])
    model = StubModel()
    batch = Local5a(model).write_drafts(section, 3, 0)
    assert (batch.drafts, batch.requested) == ((), 3)
    assert sum(batch.unusable.values()) == 0
    assert model.prompts == []


def test_max_tokens_capped() -> None:
    lines = [target(f"l{i}", f"Invented line {i}") for i in range(1, 31)]
    model = StubModel([out("")])
    Local5a(model).write_drafts(request(lines), 1, 0)
    assert model.samplings[0].max_tokens == 1024


def test_direction_and_markdown_numbers() -> None:
    rlm = "\u200f"
    text = f"{rlm}1. {SHALOM}{rlm}\n**3.** {LAYLA}\n{rlm}(4) {BAYIT}"
    batch = Local5a(StubModel([out(text)])).write_drafts(fixture_section(), 1, 0)
    (tagged,) = batch.drafts
    assert dict(tagged.draft.lines) == {"l1": SHALOM, "l3": LAYLA, "l4": BAYIT}


def test_repair_keeps_leading_number_word() -> None:
    model = StubModel([out(f"3 {SHALOM} {LAYLA}")])
    assert Local5a(model).repair_line(repair_request(), 1) == f"3 {SHALOM} {LAYLA}"
