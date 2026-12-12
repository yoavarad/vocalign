"""Translator contract and registry (ydk:contract:translator/Translator)."""

import re
from typing import Protocol

from vocalign.errors import EXIT_INVALID_INPUT, VocalignError
from vocalign.translator.entities import DraftBatch, SectionRequest

_NAME = re.compile(r"^[a-z][a-z0-9-]{0,29}$")


class Translator(Protocol):
    """Writes Hebrew only; never scores, ranks or picks."""

    @property
    def name(self) -> str:
        """Registry name matching ^[a-z][a-z0-9-]{0,29}$."""
        ...

    def write_drafts(
        self, request: SectionRequest, count: int, base_seed: int
    ) -> DraftBatch:
        """Write up to count whole-section drafts; draft i uses base_seed + i."""
        ...

    def repair_line(self, request: SectionRequest, seed: int) -> str | None:
        """Write one new line for the request's repair note, or None if unusable."""
        ...


class UnknownTranslator(VocalignError):
    """An unknown --translator name: usage error, exit 2."""

    def __init__(self, name: str, names: list[str]) -> None:
        """Build the error from the bad name and the registered names."""
        super().__init__(
            "UNKNOWN_TRANSLATOR",
            f"unknown translator {name!r}; registered: {', '.join(names)}",
            [],
            EXIT_INVALID_INPUT,
        )
        self.translator_name = name


_REGISTRY: dict[str, Translator] = {}


def register(translator: Translator) -> None:
    """Register a translator under its name; names are unique."""
    name = translator.name
    if not _NAME.fullmatch(name):
        raise ValueError(f"invalid translator name: {name!r}")
    if name in _REGISTRY:
        raise ValueError(f"translator already registered: {name}")
    _REGISTRY[name] = translator


def registered_names() -> list[str]:
    """Return the registered names, sorted."""
    return sorted(_REGISTRY)


def get_translator(name: str) -> Translator:
    """Return the translator registered under name, or raise UnknownTranslator."""
    try:
        return _REGISTRY[name]
    except KeyError:
        raise UnknownTranslator(name, registered_names()) from None
