"""ydk:req:softscore/naturalness: the model's mean per-token log-probability."""

from typing import NamedTuple

from vocalign.models import LocalModel
from vocalign.phonology.normalize import strip_marks
from vocalign.scorer import Preset


class Naturalness(NamedTuple):
    """Mean natural-log probability per token and its penalty, to 4 places."""

    mean_logprob: float
    penalty: float


def line_naturalness(model: LocalModel, hebrew: str, preset: Preset) -> Naturalness:
    """Score one line alone, without its vowel marks; raises ModelUnavailable."""
    logprobs = model.token_logprobs(strip_marks(hebrew))
    if not logprobs:  # an empty line has no tokens
        return Naturalness(0.0, 0.0)
    mean = sum(logprobs) / len(logprobs)
    return Naturalness(round(mean, 4), round(preset.naturalness_weight * -mean, 4))
