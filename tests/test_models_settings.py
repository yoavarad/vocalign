from pathlib import Path

import pytest
from pydantic import ValidationError

from vocalign.errors import ModelUnavailable
from vocalign.models import ModelSettings, Sampling


def test_sampling_defaults_are_the_step_0_spike_settings() -> None:
    s = Sampling(max_tokens=96, seed=7)
    assert (s.temperature, s.top_p, s.top_k, s.min_p) == (0.8, 0.95, 40, 0.05)
    assert (s.max_tokens, s.seed) == (96, 7)


@pytest.mark.parametrize("missing", ["max_tokens", "seed"])
def test_sampling_requires_max_tokens_and_seed(missing: str) -> None:
    values = {"max_tokens": 96, "seed": 7}
    del values[missing]
    with pytest.raises(ValidationError):
        Sampling(**values)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "bad",
    [
        {"max_tokens": 0},
        {"max_tokens": 1025},
        {"seed": -1},
        {"temperature": -0.1},
        {"temperature": 2.1},
    ],
)
def test_sampling_rejects_out_of_range_values(bad: dict[str, float]) -> None:
    values = {"max_tokens": 96, "seed": 7, **bad}
    with pytest.raises(ValidationError):
        Sampling(**values)  # type: ignore[arg-type]


def test_sampling_allows_greedy_and_edges() -> None:
    Sampling(temperature=0, max_tokens=1, seed=0)
    Sampling(temperature=2, max_tokens=1024, seed=0)


def test_settings_from_env_reads_paths_with_default_context() -> None:
    s = ModelSettings.from_env(
        {"VOCALIGN_LLM_MODEL": "m.gguf", "LLAMA_CPP_LIB_PATH": "libs"}
    )
    assert s.llm_path == Path("m.gguf")
    assert s.llama_lib_path == Path("libs")
    assert s.context_tokens == 2048
    assert s.nli_path is None
    assert s.embed_path is None


def test_settings_carry_nli_and_embed_paths_without_checking_them() -> None:
    s = ModelSettings.from_env(
        {
            "VOCALIGN_LLM_MODEL": "m.gguf",
            "LLAMA_CPP_LIB_PATH": "libs",
            "VOCALIGN_NLI_MODEL": "does/not/exist.onnx",
            "VOCALIGN_EMBED_MODEL": "nor/this.onnx",
        }
    )
    assert s.nli_path == Path("does/not/exist.onnx")
    assert s.embed_path == Path("nor/this.onnx")


@pytest.mark.parametrize(
    ("env", "name"),
    [
        ({"LLAMA_CPP_LIB_PATH": "libs"}, "VOCALIGN_LLM_MODEL"),
        ({"VOCALIGN_LLM_MODEL": "m.gguf"}, "LLAMA_CPP_LIB_PATH"),
        (
            {"VOCALIGN_LLM_MODEL": "", "LLAMA_CPP_LIB_PATH": "libs"},
            "VOCALIGN_LLM_MODEL",
        ),
    ],
)
def test_settings_from_env_names_the_unset_variable(
    env: dict[str, str], name: str
) -> None:
    with pytest.raises(ModelUnavailable) as info:
        ModelSettings.from_env(env)
    assert name in info.value.reason
    assert info.value.exit_code == 4
    assert info.value.hint


@pytest.mark.parametrize("tokens", [511, 4097])
def test_settings_reject_context_outside_512_to_4096(tokens: int) -> None:
    with pytest.raises(ValidationError):
        ModelSettings(
            llm_path=Path("m"), llama_lib_path=Path("l"), context_tokens=tokens
        )


@pytest.mark.parametrize("tokens", [512, 4096])
def test_settings_accept_context_edges(tokens: int) -> None:
    ModelSettings(llm_path=Path("m"), llama_lib_path=Path("l"), context_tokens=tokens)
