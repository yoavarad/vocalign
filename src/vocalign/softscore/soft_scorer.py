"""ydk:contract:softscore/SoftScorer. Imports the models contract, never an adapter."""

from vocalign.scorer import Preset
from vocalign.softscore.naturalness import Naturalness, line_naturalness
from vocalign.softscore.story import StoryScorer


class SoftScorer(StoryScorer):
    """Soft scores from the resident model and the two story models.

    `story` and `load` come from StoryScorer; the model is passed in already loaded.
    """

    def naturalness(self, hebrew: str, preset: Preset) -> Naturalness:
        """Naturalness of one Hebrew line; raises ModelUnavailable."""
        return line_naturalness(self._model, hebrew, preset)
