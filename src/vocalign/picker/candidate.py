"""ydk:entity:translator/Candidate: one scored Hebrew line for one target line."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from vocalign.scorer import LineScore


class Candidate(BaseModel):
    """A scored Hebrew line tagged with its source (draft or repair)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    line_id: str
    hebrew: str
    source: Literal["draft", "repair"]
    draft_index: int | None = None
    attempt: int | None = None
    score: LineScore
