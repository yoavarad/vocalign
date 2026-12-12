"""Story floor (ydk:req:softscore/story-floor; soft-scores.unit cases story and
both_directions).

Invented lines; stub language, NLI and embedding models. The penalty arithmetic is real.
"""

import math
from collections.abc import Sequence
from pathlib import Path

import pytest

from vocalign.errors import VocalignError
from vocalign.models import GeneratedText, ModelSettings, Sampling
from vocalign.models.llama_cpp_adapter import instruct_prompt
from vocalign.scorer import load_preset
from vocalign.softscore.story import (
    NliProbabilities,
    StoryCheck,
    StoryModelUnavailable,
    StoryScorer,
)

# The acceptance criteria's numbers, pinned so a retuned preset does not move them.
PRESET = load_preset().model_copy(
    update={
        "story_weight": 4,
        "story_floor_penalty": 20,
        "story_contradiction_limit": 0.5,
        "story_similarity_floor": 0.5,
    }
)
ENGLISH = ["the sun is up", "we walk home"]
HEBREW = ["shir one", "shir two"]
PREMISE = "the sun is up we walk home"
BACK = "the sun rose\nwe go home"
HYPOTHESIS = "the sun rose we go home"


class StubModel:
    """Returns a fixed back-translation and records the calls."""

    def __init__(self, text: str = BACK) -> None:
        self.text = text
        self.calls: list[tuple[str, Sampling]] = []

    @classmethod
    def load(cls, settings: ModelSettings) -> "StubModel":
        return cls()

    def generate(self, prompt: str, sampling: Sampling) -> GeneratedText:
        self.calls.append((prompt, sampling))
        return GeneratedText(self.text, False)

    def token_logprobs(self, text: str) -> list[float]:
        raise AssertionError("story reads no log-probabilities")

    def describe(self) -> dict[str, str | int]:
        return {}


class StubNli:
    """Fixed contradiction probability per direction."""

    def __init__(self, forward: float, backward: float) -> None:
        self.by_pair = {(PREMISE, HYPOTHESIS): forward, (HYPOTHESIS, PREMISE): backward}

    def probabilities(self, premise: str, hypothesis: str) -> NliProbabilities:
        contradiction = self.by_pair[premise, hypothesis]
        return NliProbabilities(contradiction, 1 - contradiction, 0.0)


class StubEmbedding:
    """Unit vectors whose cosine is the given similarity."""

    def __init__(self, similarity: float) -> None:
        other = (similarity, math.sqrt(1 - similarity**2))
        self.vectors = {PREMISE: (1.0, 0.0), HYPOTHESIS: other}

    def embed(self, text: str) -> Sequence[float]:
        return self.vectors[text]


def _story(
    contradiction: float, similarity: float, backward: float | None = None
) -> StoryCheck:
    scorer = StoryScorer(
        StubModel(),
        StubNli(contradiction, contradiction if backward is None else backward),
        StubEmbedding(similarity),
    )
    return scorer.story(ENGLISH, HEBREW, PRESET)


@pytest.mark.parametrize(
    ("contradiction", "similarity", "suspect", "penalty"),
    [
        (0.7, 0.8, "reversed", 20.8),
        (0.1, 0.3, "lost", 22.8),
        (0.9, 0.2, "reversed_and_lost", 23.2),
        (0.1, 0.9, "none", 0.4),
        (0.5, 0.5, "reversed", 22.0),  # at the limit reverses, at the floor keeps
        (0.0, -0.5, "lost", 24.0),  # negative similarity counts as 0
    ],
)
def test_suspect_kind_and_penalty(
    contradiction: float, similarity: float, suspect: str, penalty: float
) -> None:
    check = _story(contradiction, similarity)
    assert (check.suspect, check.penalty) == (suspect, penalty)
    assert (check.contradiction, check.similarity) == (contradiction, similarity)


@pytest.mark.parametrize(("forward", "backward"), [(0.2, 0.6), (0.6, 0.2)])
def test_larger_contradiction_of_both_directions_is_kept(
    forward: float, backward: float
) -> None:
    assert _story(forward, 0.9, backward).contradiction == 0.6


def test_numbers_are_rounded_to_4_places() -> None:
    check = _story(0.123456, 0.876543)
    assert (check.contradiction, check.similarity) == (0.1235, 0.8765)
    assert check.penalty == 0.494


def test_back_translation_is_greedy_and_kept() -> None:
    model = StubModel(BACK)
    scorer = StoryScorer(model, StubNli(0.0, 0.0), StubEmbedding(1.0))
    check = scorer.story(ENGLISH, HEBREW, PRESET)
    assert check.back_translation == BACK
    ((prompt, sampling),) = model.calls
    assert sampling.temperature == 0
    assert "shir one\nshir two" in prompt
    assert "one English line" in prompt
    message = prompt.removeprefix("[INST] ").removesuffix(" [/INST]\n")
    assert prompt == instruct_prompt(message)


@pytest.mark.parametrize(("lines", "tokens"), [(1, 64), (8, 288), (40, 1024)])
def test_max_tokens_grows_with_the_section(lines: int, tokens: int) -> None:
    model = StubModel(BACK)
    english = [ENGLISH[0], *[""] * (lines - 1)]

    class _Any:
        def probabilities(self, premise: str, hypothesis: str) -> NliProbabilities:
            return NliProbabilities(0.0, 1.0, 0.0)

        def embed(self, text: str) -> Sequence[float]:
            return (1.0,)

    scorer = StoryScorer(model, _Any(), _Any())
    scorer.story(english, ["shir"] * lines, PRESET)
    assert model.calls[0][1].max_tokens == tokens


def test_story_model_unavailable_exits_4() -> None:
    error = StoryModelUnavailable("embedding", "model file missing", "Set it up")
    assert isinstance(error, VocalignError)
    assert (error.code, error.exit_code) == ("STORY_MODEL_UNAVAILABLE", 4)
    assert error.message == (
        "story model embedding unavailable: model file missing. Set it up"
    )


def test_load_without_adapters_names_the_missing_setup() -> None:
    settings = ModelSettings(llm_path=Path("m"), llama_lib_path=Path("lib"))
    with pytest.raises(StoryModelUnavailable) as caught:
        StoryScorer.load(StubModel(), settings)
    assert caught.value.model == "nli"
    assert "VOCALIGN_NLI_MODEL" in caught.value.message
    assert "VOCALIGN_EMBED_MODEL" in caught.value.message
