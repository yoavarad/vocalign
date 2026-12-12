"""The ONNX story adapters (ydk:lib:softscore/nli-model and embedding-model) with
onnxruntime and tokenizers faked: no model files, no heavy packages.

The integration cases on the real models are in test_story_integration.py.
"""

import json
import math
import sys
import types
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from vocalign.models import ModelSettings
from vocalign.softscore import StoryModelUnavailable, StoryScorer
from vocalign.softscore.onnx_adapters import load_embedding, load_nli


class FakeOptions:
    def __init__(self) -> None:
        self.entries: dict[str, str] = {}

    def add_session_config_entry(self, key: str, value: str) -> None:
        self.entries[key] = value


class FakeSession:
    """Records how it was made and fed; returns the outputs set on the class."""

    outputs: list[np.ndarray]
    error: Exception | None
    made: list["FakeSession"]

    def __init__(
        self, path: str, sess_options: FakeOptions, providers: list[str]
    ) -> None:
        self.options = sess_options
        self.path = path
        self.providers = providers
        self.fed: list[dict[str, np.ndarray]] = []
        FakeSession.made.append(self)

    def get_inputs(self) -> list[types.SimpleNamespace]:
        return [types.SimpleNamespace(name=n) for n in ("input_ids", "attention_mask")]

    def run(self, names: None, feeds: dict[str, np.ndarray]) -> list[np.ndarray]:
        if FakeSession.error:
            raise FakeSession.error
        self.fed.append(feeds)
        return FakeSession.outputs


class FakeTokenizer:
    """Three tokens for any text, the last one padding."""

    calls: list[tuple[str, ...]]

    @classmethod
    def from_file(cls, path: str) -> "FakeTokenizer":
        return cls()

    def enable_truncation(self, max_length: int) -> None:
        assert max_length == 512

    def encode(self, *texts: str) -> types.SimpleNamespace:
        FakeTokenizer.calls.append(texts)
        return types.SimpleNamespace(
            ids=[1, 2, 0], attention_mask=[1, 1, 0], type_ids=[0, 0, 0]
        )


@pytest.fixture(autouse=True)
def fakes(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeSession.outputs = []
    FakeSession.error = None
    FakeSession.made = []
    FakeTokenizer.calls = []
    for name, attr, value in (
        ("onnxruntime", "InferenceSession", FakeSession),
        ("tokenizers", "Tokenizer", FakeTokenizer),
    ):
        module = types.ModuleType(name)
        setattr(module, attr, value)
        monkeypatch.setitem(sys.modules, name, module)
    ort = sys.modules["onnxruntime"]
    monkeypatch.setattr(ort, "SessionOptions", FakeOptions, raising=False)


def _repository(root: Path) -> Path:
    """A tiny model folder in the repository layout; returns the model path."""
    (root / "onnx").mkdir(parents=True)
    (root / "onnx" / "model.onnx").write_bytes(b"x")
    (root / "tokenizer.json").write_text("{}", encoding="utf-8")
    labels = {"0": "contradiction", "1": "entailment", "2": "neutral"}
    (root / "config.json").write_text(json.dumps({"id2label": labels}), "utf-8")
    return root / "onnx" / "model.onnx"


def _settings(nli: Path | None, embed: Path | None) -> ModelSettings:
    return ModelSettings(
        llm_path=Path("m"),
        llama_lib_path=Path("lib"),
        nli_path=nli,
        embed_path=embed,
    )


@pytest.fixture
def settings(tmp_path: Path) -> ModelSettings:
    return _settings(_repository(tmp_path / "nli"), _repository(tmp_path / "embed"))


LOADERS = {"nli": load_nli, "embedding": load_embedding}
CALLS: dict[str, Any] = {
    "nli": lambda m: m.probabilities("a", "b"),
    "embedding": lambda m: m.embed("a"),
}


def test_probabilities_are_named_by_the_config_labels(
    settings: ModelSettings,
) -> None:
    FakeSession.outputs = [np.array([[math.log(0.7), math.log(0.1), math.log(0.2)]])]
    result = load_nli(settings).probabilities("premise", "hypothesis")
    assert result.contradiction == pytest.approx(0.7)
    assert result.entailment == pytest.approx(0.1)
    assert result.neutral == pytest.approx(0.2)
    assert FakeTokenizer.calls == [("premise", "hypothesis")]
    (fed,) = FakeSession.made[0].fed
    assert sorted(fed) == ["attention_mask", "input_ids"]
    assert fed["input_ids"].tolist() == [[1, 2, 0]]


def test_embedding_is_the_unit_mean_of_the_unpadded_tokens(
    settings: ModelSettings,
) -> None:
    FakeSession.outputs = [np.array([[[6.0, 0.0], [0.0, 8.0], [100.0, 100.0]]])]
    assert load_embedding(settings).embed("a") == pytest.approx((0.6, 0.8))


def test_embedding_rejects_a_model_without_token_vectors(
    settings: ModelSettings,
) -> None:
    FakeSession.outputs = [np.array([[1.0, 2.0, 3.0]])]  # NLI logits
    with pytest.raises(StoryModelUnavailable, match="no vector per token"):
        load_embedding(settings).embed("a")


@pytest.mark.parametrize("model", ["nli", "embedding"])
def test_only_the_cpu_provider_is_asked_for(
    settings: ModelSettings, model: str
) -> None:
    LOADERS[model](settings)
    (session,) = FakeSession.made
    assert session.providers == ["CPUExecutionProvider"]
    assert session.options.entries == {"session.intra_op.allow_spinning": "0"}


def test_scorer_loads_each_model_once(settings: ModelSettings) -> None:
    class _Model:
        pass

    StoryScorer.load(_Model(), settings)  # ty: ignore[invalid-argument-type]
    assert [s.path for s in FakeSession.made] == [
        str(settings.nli_path),
        str(settings.embed_path),
    ]


def _unavailable(model: str, settings: ModelSettings) -> StoryModelUnavailable:
    with pytest.raises(StoryModelUnavailable) as caught:
        LOADERS[model](settings)
    error = caught.value
    assert (error.model, error.exit_code) == (model, 4)
    env = {"nli": "VOCALIGN_NLI_MODEL", "embedding": "VOCALIGN_EMBED_MODEL"}[model]
    assert env in error.hint
    return error


@pytest.mark.parametrize("package", ["onnxruntime", "tokenizers"])
@pytest.mark.parametrize("model", ["nli", "embedding"])
def test_package_missing(
    settings: ModelSettings,
    monkeypatch: pytest.MonkeyPatch,
    model: str,
    package: str,
) -> None:
    monkeypatch.setitem(sys.modules, package, None)
    assert package in _unavailable(model, settings).reason


@pytest.mark.parametrize("model", ["nli", "embedding"])
def test_path_unset(model: str) -> None:
    assert "is not set" in _unavailable(model, _settings(None, None)).reason


@pytest.mark.parametrize("model", ["nli", "embedding"])
def test_model_file_absent(tmp_path: Path, model: str) -> None:
    absent = tmp_path / "onnx" / "model.onnx"
    error = _unavailable(model, _settings(absent, absent))
    assert "file missing" in error.reason


@pytest.mark.parametrize(
    ("model", "name"),
    [
        ("nli", "tokenizer.json"),
        ("nli", "config.json"),
        ("embedding", "tokenizer.json"),
    ],
)
def test_side_file_absent(
    settings: ModelSettings, tmp_path: Path, model: str, name: str
) -> None:
    (tmp_path / {"nli": "nli", "embedding": "embed"}[model] / name).unlink()
    assert name in _unavailable(model, settings).reason


@pytest.mark.parametrize("config", ["not json", "{}", '{"id2label": {"0": "a"}}'])
def test_unusable_config(settings: ModelSettings, tmp_path: Path, config: str) -> None:
    (tmp_path / "nli" / "config.json").write_text(config, encoding="utf-8")
    _unavailable("nli", settings)


@pytest.mark.parametrize("model", ["nli", "embedding"])
def test_load_error(
    settings: ModelSettings, monkeypatch: pytest.MonkeyPatch, model: str
) -> None:
    def broken(path: str, **options: object) -> None:
        raise RuntimeError("bad graph")

    monkeypatch.setattr(sys.modules["onnxruntime"], "InferenceSession", broken)
    assert "bad graph" in _unavailable(model, settings).reason


@pytest.mark.parametrize("model", ["nli", "embedding"])
def test_runtime_error_is_not_retried(settings: ModelSettings, model: str) -> None:
    loaded = LOADERS[model](settings)
    FakeSession.error = RuntimeError("boom")
    with pytest.raises(StoryModelUnavailable) as caught:
        CALLS[model](loaded)
    assert caught.value.model == model
    assert "boom" in caught.value.reason
    assert len(FakeTokenizer.calls) == 1
