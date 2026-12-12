"""The story floor per section (ydk:req:softscore/story-floor, ADR 0011 decision 3).

The two CPU story models sit behind the NliModel and EmbeddingModel seams; their ONNX
adapters come with T-story-adapters. A suspect section is penalised and flagged,
never rejected.
"""

import importlib
from collections.abc import Sequence
from typing import Literal, NamedTuple, Protocol, Self

from pydantic import BaseModel, ConfigDict, Field

from vocalign.errors import EXIT_MODEL_UNAVAILABLE, VocalignError
from vocalign.models import LocalModel, ModelSettings, Sampling
from vocalign.scorer import Preset

_ADAPTERS = "vocalign.softscore.onnx_adapters"
_SETUP_HINT = (
    "story models need VOCALIGN_NLI_MODEL and VOCALIGN_EMBED_MODEL and their ONNX "
    "adapters (task T-story-adapters)"
)
# (proposed) wording; the [INST] wrapper is DictaLM 2.0's instruct format.
_PROMPT = (
    "[INST] Translate these Hebrew song lines into English. Write exactly one English "
    "line for each Hebrew line, in the same order, and nothing else.\n\n{lines}"
    " [/INST]\n"
)
# (proposed) Back-translation length: room per Hebrew line, within Sampling's limit.
_TOKENS_PER_LINE = 32
_TOKENS_SPARE = 32
_MAX_TOKENS = 1024


class NliProbabilities(NamedTuple):
    """NLI probabilities of one premise and hypothesis, summing to 1."""

    contradiction: float
    neutral: float
    entailment: float


class NliModel(Protocol):
    """ydk:lib:softscore/nli-model."""

    def probabilities(self, premise: str, hypothesis: str) -> NliProbabilities:
        """Probabilities for one pair; raises StoryModelUnavailable."""
        ...


class EmbeddingModel(Protocol):
    """ydk:lib:softscore/embedding-model."""

    def embed(self, text: str) -> Sequence[float]:
        """One unit vector for the text; raises StoryModelUnavailable."""
        ...


class StoryCheck(BaseModel):
    """ydk:entity:softscore/StoryCheck."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    back_translation: str
    contradiction: float = Field(ge=0, le=1)
    similarity: float = Field(ge=-1, le=1)
    suspect: Literal["none", "reversed", "lost", "reversed_and_lost"]
    penalty: float = Field(ge=0)


class StoryModelUnavailable(VocalignError):
    """ydk:exception:softscore/StoryModelUnavailable"""

    def __init__(
        self, model: Literal["nli", "embedding"], reason: str, hint: str
    ) -> None:
        """Build the error for one story model."""
        super().__init__(
            "STORY_MODEL_UNAVAILABLE",
            f"story model {model} unavailable: {reason}. {hint}",
            [],
            EXIT_MODEL_UNAVAILABLE,
        )
        self.model = model
        self.reason = reason
        self.hint = hint


class StoryScorer:
    """The story part of ydk:contract:softscore/SoftScorer."""

    def __init__(
        self, model: LocalModel, nli: NliModel, embedding: EmbeddingModel
    ) -> None:
        """Use the resident language model and the two story models."""
        self._model = model
        self._nli = nli
        self._embedding = embedding

    @classmethod
    def load(cls, model: LocalModel, settings: ModelSettings) -> Self:
        """Load the two story models; raises StoryModelUnavailable."""
        try:
            adapters = importlib.import_module(_ADAPTERS)
        except ImportError:
            raise StoryModelUnavailable(
                "nli", "the ONNX adapter cannot be imported", _SETUP_HINT
            ) from None
        return cls(
            model, adapters.load_nli(settings), adapters.load_embedding(settings)
        )

    def story(
        self, english_lines: list[str], hebrew_lines: list[str], preset: Preset
    ) -> StoryCheck:
        """Back-translate one section's Hebrew and compare it with the English."""
        back = str(
            self._model.generate(
                _PROMPT.format(lines="\n".join(hebrew_lines)),
                Sampling(
                    temperature=0,
                    max_tokens=min(
                        _MAX_TOKENS,
                        _TOKENS_SPARE + _TOKENS_PER_LINE * len(hebrew_lines),
                    ),
                    seed=0,
                ),
            )
        )
        premise = " ".join(english_lines)
        hypothesis = " ".join(back.splitlines())
        contradiction = round(
            max(
                self._nli.probabilities(premise, hypothesis).contradiction,
                self._nli.probabilities(hypothesis, premise).contradiction,
            ),
            4,
        )
        # Both are unit vectors, so the dot product is the cosine.
        cosine = sum(
            a * b
            for a, b in zip(
                self._embedding.embed(premise),
                self._embedding.embed(hypothesis),
                strict=True,
            )
        )
        similarity = round(max(-1.0, min(1.0, cosine)), 4)
        reversed_ = contradiction >= preset.story_contradiction_limit
        lost = similarity < preset.story_similarity_floor
        penalty = preset.story_weight * (1 - max(similarity, 0.0))
        if reversed_ or lost:
            penalty += preset.story_floor_penalty
        return StoryCheck(
            back_translation=back,
            contradiction=contradiction,
            similarity=similarity,
            suspect="reversed_and_lost"
            if reversed_ and lost
            else "reversed"
            if reversed_
            else "lost"
            if lost
            else "none",
            penalty=round(penalty, 4),
        )
