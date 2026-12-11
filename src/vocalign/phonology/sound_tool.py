"""The seam around one grapheme-to-phoneme tool (ydk:contract:phonology/SoundTool).

Adapters for real tools live beside this module; no tool package is imported here.
"""

from typing import Protocol

from vocalign.errors import EXIT_TOOL_UNAVAILABLE, VocalignError
from vocalign.phonology.entities import ToolName


class PhonologyUnavailable(VocalignError):
    """ydk:exception:phonology/PhonologyUnavailable: the tool cannot load or crashed."""

    def __init__(
        self, tool: str, reason: str, hint: str, line_id: str | None = None
    ) -> None:
        """Build the message from the detail template."""
        super().__init__(
            "PHONOLOGY_UNAVAILABLE",
            f"sound tool {tool} unavailable: {reason}. {hint}",
            [],
            EXIT_TOOL_UNAVAILABLE,
        )
        self.tool = tool
        self.reason = reason
        self.hint = hint
        self.line_id = line_id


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


def make_sound_tool(name: ToolName) -> SoundTool:
    """Build the adapter for a tool; commands call this, tests patch it.

    Only built adapters are selectable; any other name raises PhonologyUnavailable.
    """
    if name == "renikud":
        from vocalign.phonology.renikud import RenikudTool

        return RenikudTool()
    raise PhonologyUnavailable(
        name, "no adapter is built for it", "Use the renikud tool."
    )
