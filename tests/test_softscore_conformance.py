"""One SoftScorer offers naturalness, story and load, and satisfies SoftScoring
(ydk:contract:softscore/SoftScorer). Stub models.
"""

from typing import TYPE_CHECKING, cast

from vocalign.scorer import SoftScoring, load_preset
from vocalign.softscore import (
    Naturalness,
    NliProbabilities,
    SoftScorer,
    StoryCheck,
)

if TYPE_CHECKING:
    from vocalign.models import LocalModel
    from vocalign.translate.pipeline import SectionSoftScorer


class StubModel:
    def token_logprobs(self, text: str) -> list[float]:
        return [-1.0]

    def generate(self, prompt: str, sampling: object) -> str:
        return "la"


class StubNli:
    def probabilities(self, premise: str, hypothesis: str) -> NliProbabilities:
        return NliProbabilities(0.0, 0.0, 1.0)


class StubEmbedding:
    def embed(self, text: str) -> list[float]:
        return [1.0]


def test_one_soft_scorer_satisfies_soft_scoring() -> None:
    model = cast("LocalModel", StubModel())
    soft: SectionSoftScorer = SoftScorer(model, StubNli(), StubEmbedding())
    preset = load_preset()

    scoring: SoftScoring = soft
    natural = scoring.naturalness("la", preset)
    story = scoring.story(["la"], ["la"], preset)

    assert isinstance(natural, Naturalness)
    assert isinstance(story, StoryCheck)
    assert callable(SoftScorer.load)
