"""Report warnings that fail no hard rule (ydk:entity:scorer/Warning)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

WarningCode = Literal[
    "dropped_rhyme",
    "unreadable_word",
    "kept_text_missing",
    "override_unused",
    "search_truncated",
    "rhyme_line_unreadable",
]


class ScoreWarning(BaseModel):
    """ydk:entity:scorer/Warning (named so it does not shadow the builtin Warning)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    code: WarningCode
    line_id: str | None = None
    message: str
