"""The seam around one grapheme-to-phoneme tool (ydk:contract:phonology/SoundTool).

Adapters for real tools live beside this module; no tool package is imported here.
"""

from typing import Protocol

from vocalign.phonology.entities import ToolName


class SoundTool(Protocol):
    """One grapheme-to-phoneme tool; tests replace it with a stub."""

    def name(self) -> ToolName:
        """Tool id used in reports."""
        ...

    def phonemize_line(self, text: str) -> str:
        """Raw tool output for one normalized line (no newline); no post-processing.

        Returns space-separated phoneme tokens with stress marks. Adapters raise
        PhonologyUnavailable when the tool cannot run.
        """
        ...
