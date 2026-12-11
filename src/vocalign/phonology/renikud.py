"""ReNikud adapter (ydk:lib:phonology/renikud), CPU only.

The only module that imports the tool package (and through it onnxruntime).
"""

import functools
import os
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from vocalign.phonology.entities import ToolName
from vocalign.phonology.sound_tool import PhonologyUnavailable

MODEL_ENV = "VOCALIGN_RENIKUD_MODEL"
SETUP = (
    "Setup: run `uv sync`, download model.onnx of renikud/renikud at revision "
    f"a59c632 once into a folder outside data/, and set {MODEL_ENV} to that file "
    "(see docs/setup-renikud.md)."
)
CPU = "CPUExecutionProvider"


class _Session(Protocol):
    def get_providers(self) -> Sequence[str]: ...
    def set_providers(self, providers: list[str]) -> None: ...


class _G2P(Protocol):
    @property
    def _session(self) -> _Session: ...

    def phonemize(self, text: str) -> str: ...


@functools.cache
def load_g2p(model_path: str) -> _G2P:
    """Load the model once per process on the CPU provider only."""
    try:
        from renikud_onnx import G2P
    except ImportError as exc:
        raise _unavailable(f"package renikud-onnx not importable ({exc})") from exc
    try:
        g2p = G2P(model_path)
        session = g2p._session
        if list(session.get_providers()) != [CPU]:
            session.set_providers([CPU])
    except Exception as exc:
        raise _unavailable(f"model {model_path} failed to load ({exc})") from exc
    return g2p


class RenikudTool:
    """SoundTool for ReNikud; loads the model from VOCALIGN_RENIKUD_MODEL."""

    def __init__(self) -> None:
        """Load the model, or raise PhonologyUnavailable with the setup step."""
        self._g2p = load_g2p(_model_path())

    def name(self) -> ToolName:
        """Tool id used in reports."""
        return "renikud"

    def phonemize_line(self, text: str) -> str:
        """Raw tool output for one line; a raising call is not retried."""
        try:
            return self._g2p.phonemize(text)
        except Exception as exc:
            raise _unavailable(f"runtime error ({exc})") from exc

    def execution_providers(self) -> list[str]:
        """Return the onnxruntime providers of the loaded session."""
        return list(self._g2p._session.get_providers())


def _model_path() -> str:
    value = os.environ.get(MODEL_ENV)
    if not value:
        raise _unavailable(f"{MODEL_ENV} is not set")
    if not Path(value).is_file():
        raise _unavailable(f"model file {value} not found")
    return value


def _unavailable(reason: str) -> PhonologyUnavailable:
    return PhonologyUnavailable("renikud", reason, SETUP)
