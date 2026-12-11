"""ydk:entity:models/Sampling and ydk:entity:models/ModelSettings."""

from collections.abc import Mapping
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from vocalign.errors import ModelUnavailable

SETUP_HINT = (
    "install with `uv sync --group translator`, then set VOCALIGN_LLM_MODEL and "
    "LLAMA_CPP_LIB_PATH as in docs/research/models.md#setup"
)

LLM_ENV = "VOCALIGN_LLM_MODEL"
LIB_ENV = "LLAMA_CPP_LIB_PATH"
NLI_ENV = "VOCALIGN_NLI_MODEL"
EMBED_ENV = "VOCALIGN_EMBED_MODEL"


class Sampling(BaseModel):
    """Sampling settings for one generate call (defaults: the step 0 spike's)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    temperature: float = Field(default=0.8, ge=0, le=2)
    top_p: float = 0.95
    top_k: int = 40
    min_p: float = 0.05
    max_tokens: int = Field(ge=1, le=1024)
    seed: int = Field(ge=0)


class ModelSettings(BaseModel):
    """Where the local models are and how the language model is loaded.

    The NLI and embedding paths are carried, not checked here: the soft scorer
    validates them when it loads, so the language model can load alone.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    llm_path: Path
    llama_lib_path: Path
    context_tokens: int = Field(default=2048, ge=512, le=4096)
    nli_path: Path | None = None
    embed_path: Path | None = None

    @classmethod
    def from_env(cls, environ: Mapping[str, str]) -> "ModelSettings":
        """Read the settings from environment variables.

        Raises ModelUnavailable when VOCALIGN_LLM_MODEL or LLAMA_CPP_LIB_PATH is unset.
        """
        for name in (LLM_ENV, LIB_ENV):
            if not environ.get(name):
                raise ModelUnavailable(f"{name} is not set", SETUP_HINT)
        return cls(
            llm_path=Path(environ[LLM_ENV]),
            llama_lib_path=Path(environ[LIB_ENV]),
            nli_path=_optional_path(environ.get(NLI_ENV)),
            embed_path=_optional_path(environ.get(EMBED_ENV)),
        )


def _optional_path(value: str | None) -> Path | None:
    return Path(value) if value else None
