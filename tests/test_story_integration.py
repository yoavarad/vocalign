"""ydk:test:softscore/story-models.integration: the real NLI and embedding models.

Opt-in (`uv run --group translator pytest -m story`); skipped when the tokenizers
package or a model is absent. Never run in CI. The language model is a stub that
returns a fixed back-translation. Sentences are invented.
"""

import importlib.util
import os
import statistics
import time
from pathlib import Path

import pytest

from vocalign.models import GeneratedText, ModelSettings, Sampling
from vocalign.scorer import load_preset
from vocalign.softscore import StoryCheck, StoryScorer
from vocalign.softscore.onnx_adapters import (
    OnnxEmbeddingModel,
    OnnxNliModel,
    load_embedding,
    load_nli,
)

_nli = os.environ.get("VOCALIGN_NLI_MODEL", "")
_embed = os.environ.get("VOCALIGN_EMBED_MODEL", "")

pytestmark = [
    pytest.mark.story,
    pytest.mark.skipif(
        importlib.util.find_spec("tokenizers") is None,
        reason="tokenizers not installed: uv sync --group translator",
    ),
    pytest.mark.skipif(
        not (_nli and Path(_nli).is_file() and _embed and Path(_embed).is_file()),
        reason=(
            "story models not installed: set VOCALIGN_NLI_MODEL and "
            "VOCALIGN_EMBED_MODEL to the model.onnx files "
            "(docs/research/story-models.md)"
        ),
    ),
]

SECTION = [
    "The morning bus is running late again",
    "I count the puddles on the empty street",
    "A paper bag is dancing in the rain",
    "My coffee's cold, my shoes are full of sleet",
    "But you are waiting at the other end",
    "With two umbrellas and an easy smile",
    "So let the sky do anything it wants",
    "I'll walk the rest of it, mile after mile",
]
SECTION_BACK = [
    "The bus in the morning is late once more",
    "I am counting puddles on a street with no one",
    "A paper bag dances in the rain",
    "The coffee is cold and my shoes are full of snow",
    "But you wait for me at the other side",
    "With two umbrellas and a light smile",
    "So the sky can do whatever it likes",
    "I will walk the rest, mile after mile",
]


class StubModel:
    """ydk:contract:models/LocalModel with a fixed back-translation."""

    def __init__(self, back_translation: str) -> None:
        self.back_translation = back_translation

    @classmethod
    def load(cls, settings: ModelSettings) -> "StubModel":
        return cls("")

    def generate(self, prompt: str, sampling: Sampling) -> GeneratedText:
        return GeneratedText(self.back_translation, False)

    def token_logprobs(self, text: str) -> list[float]:
        raise AssertionError("story reads no log-probabilities")

    def describe(self) -> dict[str, str | int]:
        return {}


@pytest.fixture(scope="module")
def models() -> tuple[OnnxNliModel, OnnxEmbeddingModel]:
    settings = ModelSettings(
        llm_path=Path("unused"),
        llama_lib_path=Path("unused"),
        nli_path=Path(_nli),
        embed_path=Path(_embed),
    )
    return load_nli(settings), load_embedding(settings)


def _check(
    models: tuple[OnnxNliModel, OnnxEmbeddingModel],
    english: list[str],
    back: list[str],
) -> StoryCheck:
    scorer = StoryScorer(StubModel("\n".join(back)), *models)
    return scorer.story(english, ["shir"] * len(english), load_preset())


def test_reversal(models: tuple[OnnxNliModel, OnnxEmbeddingModel]) -> None:
    check = _check(
        models,
        ["He always remembers to lock the front door."],
        ["He never remembers to lock the front door."],
    )
    print(check)
    assert check.suspect == "reversed"


def test_paraphrase(models: tuple[OnnxNliModel, OnnxEmbeddingModel]) -> None:
    check = _check(
        models,
        ["We walked home slowly after dinner."],
        ["After dinner we took our time walking home."],
    )
    print(check)
    assert check.suspect == "none"


def test_cpu_time(models: tuple[OnnxNliModel, OnnxEmbeddingModel]) -> None:
    _check(models, SECTION, SECTION_BACK)  # warm-up
    times = []
    for _ in range(10):
        start = time.perf_counter()
        _check(models, SECTION, SECTION_BACK)
        times.append(time.perf_counter() - start)
    mean = statistics.mean(times)
    print(f"story check of an 8-line section: mean {mean:.3f} s")
    assert mean <= 2


def test_cpu_only(models: tuple[OnnxNliModel, OnnxEmbeddingModel]) -> None:
    for model in models:
        assert model.session.get_providers() == ["CPUExecutionProvider"]
