"""Pluggable translators: contract, registry and entities (contract side only)."""

from vocalign.translator.entities import (
    DraftBatch,
    Effort,
    FailingCandidate,
    LineTarget,
    RepairNote,
    SectionRequest,
    TaggedDraft,
    draft_seed,
    repair_seed,
)
from vocalign.translator.local5a import Local5a
from vocalign.translator.registry import (
    Translator,
    UnknownTranslator,
    get_translator,
    register,
    registered_names,
)

__all__ = [
    "DraftBatch",
    "Effort",
    "FailingCandidate",
    "LineTarget",
    "Local5a",
    "RepairNote",
    "SectionRequest",
    "TaggedDraft",
    "Translator",
    "UnknownTranslator",
    "draft_seed",
    "get_translator",
    "register",
    "registered_names",
    "repair_seed",
]
