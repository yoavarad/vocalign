"""ydk:contract:softscore/SoftScorer. Imports the models contract, never an adapter."""

from vocalign.models import LocalModel
from vocalign.scorer import Preset
from vocalign.softscore.naturalness import Naturalness, line_naturalness


class SoftScorer:
    """Soft scores from the resident model, which is passed in already loaded."""

    def __init__(self, model: LocalModel) -> None:
        """Keep the loaded model."""
        self._model = model

    def naturalness(self, hebrew: str, preset: Preset) -> Naturalness:
        """Naturalness of one Hebrew line; raises ModelUnavailable."""
        return line_naturalness(self._model, hebrew, preset)
