"""onnxruntime CPU adapters behind the NliModel and EmbeddingModel seams
(ydk:lib:softscore/nli-model, ydk:lib:softscore/embedding-model).

The only module that imports tokenizers, and only when a model is loaded. A model
path points at onnx/model.onnx inside the repository layout; tokenizer.json and
config.json sit one folder up. Models and numbers: docs/research/story-models.md.
"""

import importlib
import json
from pathlib import Path
from typing import Any, Literal

import numpy as np

from vocalign.models import ModelSettings
from vocalign.models.settings import EMBED_ENV, NLI_ENV
from vocalign.softscore.story import NliProbabilities, StoryModelUnavailable

Dynamic = Any  # an onnxruntime or tokenizers object with no stubs
Story = Literal["nli", "embedding"]

_MAX_TOKENS = 512  # as measured in the research
_ENV: dict[Story, str] = {"nli": NLI_ENV, "embedding": EMBED_ENV}


def _unavailable(model: Story, reason: str) -> StoryModelUnavailable:
    hint = (
        "install with `uv sync --group translator`, then set "
        f"{_ENV[model]} to the model's onnx/model.onnx as in "
        "docs/research/story-models.md"
    )
    return StoryModelUnavailable(model, reason, hint)


class _OnnxModel:
    """One tokenizer and one CPU-only inference session."""

    name: Story
    side_files: tuple[str, ...] = ("tokenizer.json",)

    def __init__(self, path: Path | None) -> None:
        """Load the model at the path; raises StoryModelUnavailable."""
        try:
            onnxruntime = importlib.import_module("onnxruntime")
            tokenizers = importlib.import_module("tokenizers")
        except ImportError as error:
            raise _unavailable(self.name, f"package missing: {error}") from None
        if path is None:
            raise _unavailable(self.name, f"{_ENV[self.name]} is not set")
        root = path.parent.parent
        for needed in (path, *(root / name for name in self.side_files)):
            if not needed.is_file():
                raise _unavailable(self.name, f"model file missing: {needed}")
        # Both packages raise their own classes, some plain Exception.
        try:
            self._tokenizer: Dynamic = tokenizers.Tokenizer.from_file(
                str(root / "tokenizer.json")
            )
            self._tokenizer.enable_truncation(_MAX_TOKENS)
            options = onnxruntime.SessionOptions()
            # The two models take turns; spinning idle threads of one slow the other
            # down (1.7 s against 0.1 s per 8-line section on the laptop).
            options.add_session_config_entry("session.intra_op.allow_spinning", "0")
            self.session: Dynamic = onnxruntime.InferenceSession(
                str(path), sess_options=options, providers=["CPUExecutionProvider"]
            )
            self._read_config(root)
        except Exception as error:
            raise _unavailable(self.name, f"load failed: {error}") from error

    def _read_config(self, root: Path) -> None:
        """Read what the adapter needs from the model's config."""

    def _run(self, *texts: str) -> tuple[np.ndarray, np.ndarray]:
        """First output for one text or pair, and the attention mask."""
        try:
            encoding = self._tokenizer.encode(*texts)
            values = {
                "input_ids": encoding.ids,
                "attention_mask": encoding.attention_mask,
                "token_type_ids": encoding.type_ids,
            }
            feeds = {
                i.name: np.array([values[i.name]], dtype=np.int64)
                for i in self.session.get_inputs()
            }
            output = np.asarray(self.session.run(None, feeds)[0], dtype=np.float64)
        except Exception as error:
            raise _unavailable(self.name, f"runtime error: {error}") from error
        return output[0], np.array(encoding.attention_mask, dtype=np.float64)


class OnnxNliModel(_OnnxModel):
    """ydk:lib:softscore/nli-model."""

    name: Story = "nli"
    side_files = ("tokenizer.json", "config.json")

    def _read_config(self, root: Path) -> None:
        config = json.loads((root / "config.json").read_text(encoding="utf-8"))
        index = {v.lower(): int(k) for k, v in config["id2label"].items()}
        self._order = [index[name] for name in NliProbabilities._fields]

    def probabilities(self, premise: str, hypothesis: str) -> NliProbabilities:
        """Probabilities for one pair; raises StoryModelUnavailable."""
        logits, _ = self._run(premise, hypothesis)
        weights = np.exp(logits - logits.max())
        weights /= weights.sum()
        return NliProbabilities(*(float(weights[i]) for i in self._order))


class OnnxEmbeddingModel(_OnnxModel):
    """ydk:lib:softscore/embedding-model."""

    name: Story = "embedding"

    def embed(self, text: str) -> tuple[float, ...]:
        """One unit vector: mean of the token vectors; raises StoryModelUnavailable."""
        tokens, mask = self._run(text)
        # The NLI model also loads here; its logits would broadcast into a vector.
        if tokens.ndim != 2 or len(tokens) != len(mask):
            raise _unavailable(
                self.name, "runtime error: the model gives no vector per token"
            )
        mean = (tokens * mask[:, None]).sum(axis=0) / mask.sum()
        return tuple((mean / np.linalg.norm(mean)).tolist())


def load_nli(settings: ModelSettings) -> OnnxNliModel:
    """Load the NLI model of VOCALIGN_NLI_MODEL."""
    return OnnxNliModel(settings.nli_path)


def load_embedding(settings: ModelSettings) -> OnnxEmbeddingModel:
    """Load the embedding model of VOCALIGN_EMBED_MODEL."""
    return OnnxEmbeddingModel(settings.embed_path)
