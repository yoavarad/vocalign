"""ydk:contract:models/LocalModel: the seam the translator and soft scorer use."""

from typing import Protocol, Self

from vocalign.models.settings import ModelSettings, Sampling


class GeneratedText(str):
    """Generated text (a plain str) that also says whether it was cut off.

    cut_off is True when generation stopped at max_tokens, not at the model's own end.
    """

    cut_off: bool

    def __new__(cls, text: str, cut_off: bool) -> Self:
        """Wrap text with its cut_off flag."""
        obj = super().__new__(cls, text)
        obj.cut_off = cut_off
        return obj


class LocalModel(Protocol):
    """The resident local language model, loaded once per run."""

    @classmethod
    def load(cls, settings: ModelSettings) -> Self:
        """Load the model on the GPU; raises ModelUnavailable."""
        ...

    def generate(self, prompt: str, sampling: Sampling) -> GeneratedText:
        """Text for the prompt (without it); same prompt, settings, seed: same text."""
        ...

    def token_logprobs(self, text: str) -> list[float]:
        """Natural-log probability of each token after the beginning-of-text token."""
        ...

    def describe(self) -> dict[str, str | int]:
        """model, revision, bytes and runtime, for the run log."""
        ...
