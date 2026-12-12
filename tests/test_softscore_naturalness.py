"""Naturalness soft score (ydk:req:softscore/naturalness; soft-scores.unit case
naturalness). Stub model; invented text with no Hebrew letters.
"""

import ast
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

import pytest

import vocalign.softscore
from vocalign.errors import ModelUnavailable
from vocalign.scorer import Preset, load_preset
from vocalign.softscore import Naturalness, SoftScorer

if TYPE_CHECKING:
    from vocalign.models import LocalModel

PRESET: Preset = load_preset()


class StubModel:
    def __init__(self, logprobs: list[float]) -> None:
        self.logprobs = logprobs
        self.seen: list[str] = []

    def token_logprobs(self, text: str) -> list[float]:
        self.seen.append(text)
        return self.logprobs


class FailingModel:
    def token_logprobs(self, text: str) -> list[float]:
        raise ModelUnavailable("runtime error: boom", "hint")


def scorer(model: object) -> SoftScorer:
    # Naturalness never touches the two story models.
    return SoftScorer(cast("LocalModel", model), cast("Any", None), cast("Any", None))


def test_mean_and_penalty() -> None:
    result = scorer(StubModel([-1.0, -2.0, -3.0])).naturalness("la la", PRESET)

    assert PRESET.naturalness_weight == 0.5
    assert result == Naturalness(mean_logprob=-2.0, penalty=1.0)


def test_rounded_to_four_places_from_the_unrounded_mean() -> None:
    preset = PRESET.model_copy(update={"naturalness_weight": 3.0})

    result = scorer(StubModel([-1.0, -1.0, -2.0])).naturalness("la", preset)

    assert result == Naturalness(mean_logprob=-1.3333, penalty=4.0)


def test_vowel_marks_are_removed_before_scoring() -> None:
    model = StubModel([-1.0])
    soft = scorer(model)

    marked = soft.naturalness("la\u05b8 la\u05bc\u0591,  la\u05c1!", PRESET)
    plain = soft.naturalness("la la,  la!", PRESET)

    assert marked == plain
    assert model.seen == ["la la,  la!", "la la,  la!"]


def test_no_tokens_scores_zero() -> None:
    result = scorer(StubModel([])).naturalness("", PRESET)

    assert result == Naturalness(mean_logprob=0.0, penalty=0.0)


def test_model_failure_propagates() -> None:
    with pytest.raises(ModelUnavailable):
        scorer(FailingModel()).naturalness("la", PRESET)


def test_imports_no_adapter_and_no_translator() -> None:
    imported: set[str] = set()
    for path in Path(vocalign.softscore.__file__).parent.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                imported.add(node.module or "")
    banned = ("llama", "vocalign.translat", "vocalign.models.llama")
    assert imported
    assert not [name for name in imported if name.startswith(banned)]
