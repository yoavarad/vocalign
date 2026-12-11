"""ReNikud adapter failure modes and factory, with the tool package faked.

The fake replaces the renikud_onnx module (the library boundary); no model is loaded.
"""

import sys
import types
from collections.abc import Iterator
from pathlib import Path

import pytest

from vocalign.errors import EXIT_TOOL_UNAVAILABLE
from vocalign.phonology import PhonologyUnavailable, SoundTool, make_sound_tool, renikud
from vocalign.phonology.syllables import STRESS


class FakeSession:
    """Stands in for an onnxruntime session; starts with a non-CPU provider."""

    def __init__(self) -> None:
        """Start with Azure and CPU, as this onnxruntime build lists them."""
        self.providers = ["AzureExecutionProvider", "CPUExecutionProvider"]

    def get_providers(self) -> list[str]:
        """Return the current providers."""
        return self.providers

    def set_providers(self, providers: list[str]) -> None:
        """Replace the providers."""
        self.providers = providers


class FakeG2P:
    """Stands in for renikud_onnx.G2P; counts model loads."""

    loads = 0

    def __init__(self, model_path: str) -> None:
        """Count one model load."""
        FakeG2P.loads += 1
        self.model_path = model_path
        self._session = FakeSession()

    def phonemize(self, text: str) -> str:
        """Return a hand-written phoneme string."""
        return {"דג": f"d{STRESS}ag"}[text]


@pytest.fixture
def model(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "model.onnx"
    path.write_bytes(b"fake")
    monkeypatch.setenv(renikud.MODEL_ENV, str(path))
    return path


@pytest.fixture
def fake_package(monkeypatch: pytest.MonkeyPatch) -> Iterator[type[FakeG2P]]:
    module = types.ModuleType("renikud_onnx")
    setattr(module, "G2P", FakeG2P)  # noqa: B010
    monkeypatch.setitem(sys.modules, "renikud_onnx", module)
    FakeG2P.loads = 0
    renikud.load_g2p.cache_clear()
    yield FakeG2P
    renikud.load_g2p.cache_clear()


def test_phonemize_line_returns_raw_tool_output(
    model: Path, fake_package: type[FakeG2P]
) -> None:
    tool = renikud.RenikudTool()

    assert tool.name() == "renikud"
    assert tool.phonemize_line("דג") == f"d{STRESS}ag"


def test_model_loaded_once_per_process(
    model: Path, fake_package: type[FakeG2P]
) -> None:
    renikud.RenikudTool()
    renikud.RenikudTool()

    assert fake_package.loads == 1


def test_session_restricted_to_cpu(model: Path, fake_package: type[FakeG2P]) -> None:
    tool = renikud.RenikudTool()

    assert tool.execution_providers() == ["CPUExecutionProvider"]


def test_package_missing_raises_unavailable(
    model: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.modules, "renikud_onnx", None)
    renikud.load_g2p.cache_clear()

    with pytest.raises(PhonologyUnavailable) as info:
        renikud.RenikudTool()

    assert info.value.exit_code == EXIT_TOOL_UNAVAILABLE
    assert info.value.code == "PHONOLOGY_UNAVAILABLE"
    assert "renikud-onnx" in info.value.message
    assert "uv sync" in info.value.message


def test_model_env_unset_raises_unavailable(
    fake_package: type[FakeG2P], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(renikud.MODEL_ENV, raising=False)

    with pytest.raises(PhonologyUnavailable) as info:
        renikud.RenikudTool()

    assert renikud.MODEL_ENV in info.value.message
    assert fake_package.loads == 0


def test_model_file_missing_raises_unavailable(
    tmp_path: Path, fake_package: type[FakeG2P], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(renikud.MODEL_ENV, str(tmp_path / "absent.onnx"))

    with pytest.raises(PhonologyUnavailable) as info:
        renikud.RenikudTool()

    assert "absent.onnx" in info.value.message
    assert renikud.MODEL_ENV in info.value.message
    assert fake_package.loads == 0


def test_model_load_error_raises_unavailable(
    model: Path, fake_package: type[FakeG2P], monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(self: FakeG2P, model_path: str) -> None:
        raise RuntimeError("bad model file")

    monkeypatch.setattr(FakeG2P, "__init__", broken)

    with pytest.raises(PhonologyUnavailable) as info:
        renikud.RenikudTool()

    assert "bad model file" in info.value.message


def test_raising_call_raises_unavailable_without_retry(
    model: Path, fake_package: type[FakeG2P], monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = []

    def broken(self: FakeG2P, text: str) -> str:
        calls.append(text)
        raise RuntimeError("onnx failure")

    monkeypatch.setattr(FakeG2P, "phonemize", broken)
    tool = renikud.RenikudTool()

    with pytest.raises(PhonologyUnavailable) as info:
        tool.phonemize_line("דג")

    assert "onnx failure" in info.value.message
    assert info.value.exit_code == EXIT_TOOL_UNAVAILABLE
    assert calls == ["דג"]


def test_factory_builds_renikud(model: Path, fake_package: type[FakeG2P]) -> None:
    tool: SoundTool = make_sound_tool("renikud")

    assert tool.name() == "renikud"


def test_factory_refuses_unbuilt_adapter() -> None:
    with pytest.raises(PhonologyUnavailable) as info:
        make_sound_tool("phonikud")

    assert "phonikud" in info.value.message
