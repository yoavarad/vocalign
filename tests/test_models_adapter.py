"""ydk:test:models/llama-cpp.unit: the adapter with llama_cpp replaced by a fake.

No model, no GPU. Prompts and words are invented.
"""

import gc
import math
import sys
import types
import weakref
from pathlib import Path
from typing import Any, ClassVar

import numpy as np
import pytest

from vocalign.errors import ModelUnavailable
from vocalign.models import GeneratedText, ModelSettings, Sampling
from vocalign.models import llama_cpp_adapter as adapter

Dynamic = Any  # a llama.cpp object or call result with no stubs

# Fake PINNED_BYTES: a file of the real 4.3 GB size fills a Windows CI disk.
SIZE = 4096
REAL_PINNED_BYTES = adapter.PINNED_BYTES  # before the fixture patches it


class FakeLlama:
    """Stands in for llama_cpp.Llama. Tokens are one per word, after a BOS of 1."""

    created: ClassVar[list["FakeLlama"]] = []
    fail: Exception | None = None
    offload_line = b"load_tensors: offloaded 33/33 layers to GPU\n"
    finish_reason = "stop"
    completion_error: Exception | None = None
    scores_matrix: Dynamic = None

    def __init__(self, **kwargs: Dynamic) -> None:
        if FakeLlama.fail:
            raise FakeLlama.fail
        self.kwargs = kwargs
        self.resets = 0
        self.calls: list[dict[str, Dynamic]] = []
        self.evaluated: list[int] = []
        FakeLlama.created.append(self)
        fake_module = sys.modules["llama_cpp"]
        callback = fake_module.log_callback
        if callback is not None and self.offload_line:
            callback(2, self.offload_line, None)

    def tokenize(
        self, data: bytes, add_bos: bool = True, special: bool = False
    ) -> list[int]:
        words = data.decode("utf-8").split()
        return ([1] if add_bos else []) + [10 + i for i in range(len(words))]

    def reset(self) -> None:
        self.resets += 1

    def eval(self, tokens: list[int]) -> None:
        self.evaluated = tokens
        self.n_tokens = len(tokens)

    @property
    def scores(self) -> Dynamic:
        return FakeLlama.scores_matrix

    def create_completion(
        self, prompt: Dynamic, **kwargs: Dynamic
    ) -> dict[str, Dynamic]:
        if FakeLlama.completion_error:
            raise FakeLlama.completion_error
        self.calls.append({"prompt": prompt, **kwargs})
        return {
            "choices": [{"text": "  hello there", "finish_reason": self.finish_reason}]
        }


def make_fake_module() -> types.SimpleNamespace:
    module = types.SimpleNamespace(
        __version__="0.3.37",
        Llama=FakeLlama,
        log_callback=None,
        llama_log_callback=lambda fn: fn,
        llama_supports_gpu_offload=lambda: True,
    )

    def log_set(callback: Dynamic, user_data: Dynamic) -> None:
        module.log_callback = callback

    module.llama_log_set = log_set
    return module


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModelSettings:
    """Give valid settings, a fake llama_cpp and a model file of the pinned size."""
    model = tmp_path / "model.gguf"
    with model.open("wb") as f:
        f.truncate(SIZE)
    libs = tmp_path / "libs"
    libs.mkdir()
    FakeLlama.created = []
    FakeLlama.fail = None
    FakeLlama.finish_reason = "stop"
    FakeLlama.completion_error = None
    FakeLlama.scores_matrix = None
    FakeLlama.offload_line = b"load_tensors: offloaded 33/33 layers to GPU\n"
    monkeypatch.setattr(adapter, "PINNED_BYTES", SIZE)
    monkeypatch.setitem(sys.modules, "llama_cpp", make_fake_module())
    monkeypatch.setattr(adapter, "_load_backends", lambda lib: None)
    monkeypatch.setattr(adapter, "_add_cuda_dll_dirs", lambda: None)
    monkeypatch.setattr(adapter, "free_gpu_mib", lambda: 700)
    monkeypatch.setenv("LLAMA_CPP_LIB_PATH", "")  # restored after the test
    return ModelSettings(llm_path=model, llama_lib_path=libs)


def load(settings: ModelSettings) -> adapter.LlamaCppModel:
    return adapter.LlamaCppModel.load(settings)


def reason_of(settings: ModelSettings) -> ModelUnavailable:
    with pytest.raises(ModelUnavailable) as info:
        load(settings)
    assert info.value.exit_code == 4
    assert info.value.hint
    return info.value


def test_load_offloads_all_layers_and_reports_them(env: ModelSettings) -> None:
    model = load(env)
    kwargs = FakeLlama.created[0].kwargs
    assert kwargs["model_path"] == str(env.llm_path)
    assert kwargs["n_gpu_layers"] == -1
    assert kwargs["n_ctx"] == 2048
    assert kwargs["logits_all"] is True
    assert model.offloaded_layers == (33, 33)


def test_load_points_llama_cpp_at_the_library_folder(
    env: ModelSettings, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[Path] = []
    monkeypatch.setattr(adapter, "_load_backends", seen.append)
    load(env)
    assert seen == [env.llama_lib_path]
    import os

    assert os.environ["LLAMA_CPP_LIB_PATH"] == str(env.llama_lib_path)


def test_package_missing(env: ModelSettings, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "llama_cpp", None)
    err = reason_of(env)
    assert "package" in err.reason
    assert "uv sync --group translator" in err.hint


def test_model_file_absent(env: ModelSettings) -> None:
    env.llm_path.unlink()
    assert "missing" in reason_of(env).reason


def test_model_file_wrong_size(env: ModelSettings) -> None:
    env.llm_path.write_bytes(b"short")
    err = reason_of(env)
    assert "wrong size" in err.reason
    assert str(SIZE) in err.reason


def test_library_path_not_a_folder(env: ModelSettings) -> None:
    env.llama_lib_path.rmdir()
    assert "LLAMA_CPP_LIB_PATH" in reason_of(env).reason


def test_library_load_fails(
    env: ModelSettings, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(lib: Path) -> None:
        raise OSError("not a valid library")

    monkeypatch.setattr(adapter, "_load_backends", boom)
    err = reason_of(env)
    assert "LLAMA_CPP_LIB_PATH" in err.reason
    assert "not a valid library" in err.reason


def test_import_fails_loading_the_shared_library(
    env: ModelSettings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        adapter.importlib,
        "import_module",
        lambda name: (_ for _ in ()).throw(
            RuntimeError("Failed to load shared library")
        ),
    )
    assert "LLAMA_CPP_LIB_PATH" in reason_of(env).reason


def test_build_without_gpu_support(
    env: ModelSettings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        sys.modules["llama_cpp"], "llama_supports_gpu_offload", lambda: False
    )
    assert "GPU" in reason_of(env).reason
    assert not FakeLlama.created


def test_out_of_memory_reports_free_memory(env: ModelSettings) -> None:
    FakeLlama.fail = ValueError("Failed to create llama_context")
    err = reason_of(env)
    assert "out of GPU memory" in err.reason
    assert err.free_mib == 700


def test_allocation_message_is_out_of_memory(env: ModelSettings) -> None:
    FakeLlama.fail = RuntimeError("CUDA error: out of memory")
    assert reason_of(env).free_mib == 700


def test_other_load_error_is_runtime_error(env: ModelSettings) -> None:
    FakeLlama.fail = ValueError("bad header")
    err = reason_of(env)
    assert "runtime error" in err.reason
    assert "bad header" in err.reason
    assert err.free_mib is None


def test_partial_offload_is_refused(env: ModelSettings) -> None:
    FakeLlama.offload_line = b"load_tensors: offloaded 20/33 layers to GPU\n"
    err = reason_of(env)
    assert "20 of 33" in err.reason


def test_generate_passes_sampling_and_returns_text_with_stop_reason(
    env: ModelSettings,
) -> None:
    model = load(env)
    out = model.generate(
        "[INST] say hi [/INST]\n", Sampling(max_tokens=30, seed=7, temperature=0.5)
    )
    assert out == "hello there"
    assert isinstance(out, GeneratedText)
    assert out.cut_off is False
    llm = FakeLlama.created[0]
    call = llm.calls[0]
    assert call["prompt"] == [1, 10, 11, 12, 13]
    assert call["max_tokens"] == 30
    assert call["seed"] == 7
    assert call["temperature"] == 0.5
    assert (call["top_p"], call["top_k"], call["min_p"]) == (0.95, 40, 0.05)
    assert llm.resets >= 1


def test_generate_reports_cut_off_at_max_tokens(env: ModelSettings) -> None:
    FakeLlama.finish_reason = "length"
    out = load(env).generate("a b", Sampling(max_tokens=5, seed=1))
    assert out.cut_off is True


def test_generate_tokenizes_with_bos_and_special_tokens(
    env: ModelSettings, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: dict[str, Dynamic] = {}
    original = FakeLlama.tokenize

    def spy(
        self: FakeLlama, data: bytes, add_bos: bool = True, special: bool = False
    ) -> list[int]:
        seen.update(add_bos=add_bos, special=special)
        return original(self, data, add_bos, special)

    monkeypatch.setattr(FakeLlama, "tokenize", spy)
    load(env).generate("a b", Sampling(max_tokens=5, seed=1))
    assert seen == {"add_bos": True, "special": True}


def test_generate_runtime_error(env: ModelSettings) -> None:
    model = load(env)
    FakeLlama.completion_error = RuntimeError("decode failed")
    with pytest.raises(ModelUnavailable) as info:
        model.generate("a", Sampling(max_tokens=5, seed=1))
    assert "runtime error" in info.value.reason
    assert "decode failed" in info.value.reason
    assert info.value.exit_code == 4


def test_token_logprobs_one_value_per_token_after_bos(env: ModelSettings) -> None:
    # "a b c" -> tokens [1, 10, 11, 12]; row i predicts token i+1; vocabulary of 14.
    rows = np.zeros((4, 14))
    rows[0, 10] = 2.0
    rows[1, 11] = 1.0
    rows[2, 12] = -1.0
    FakeLlama.scores_matrix = rows
    values = load(env).token_logprobs("a b c")
    assert len(values) == 3

    def expected(row: int, token: int) -> float:
        r = rows[row]
        return float(r[token] - math.log(np.exp(r).sum()))

    assert values == pytest.approx(
        [expected(0, 10), expected(1, 11), expected(2, 12)], abs=1e-9
    )
    assert all(v <= 0 for v in values)
    assert FakeLlama.created[0].evaluated == [1, 10, 11, 12]


def test_token_logprobs_empty_text_has_no_tokens(env: ModelSettings) -> None:
    assert load(env).token_logprobs("") == []


def test_token_logprobs_runtime_error(env: ModelSettings) -> None:
    model = load(env)
    FakeLlama.scores_matrix = None  # indexing None fails
    with pytest.raises(ModelUnavailable) as info:
        model.token_logprobs("a b")
    assert "runtime error" in info.value.reason


def test_describe_names_model_revision_bytes_and_runtime(env: ModelSettings) -> None:
    info = load(env).describe()
    assert (
        info["model"]
        == "dicta-il/dictalm2.0-instruct-GGUF dictalm2.0-instruct.Q4_K_M.gguf"
    )
    assert info["revision"] == "9ed3346a1440643825287abf86e28800005ec9b3"
    assert info["bytes"] == SIZE
    assert REAL_PINNED_BYTES == 4_374_991_808
    assert info["runtime"] == "llama-cpp-python 0.3.37"


def test_instruct_prompt_wraps_a_message() -> None:
    assert adapter.instruct_prompt("hello") == "[INST] hello [/INST]\n"


def test_free_gpu_mib_reads_nvidia_smi(monkeypatch: pytest.MonkeyPatch) -> None:
    import subprocess

    result = subprocess.CompletedProcess([], 0, stdout="812\n", stderr="")
    monkeypatch.setattr(adapter.subprocess, "run", lambda *a, **k: result)
    assert adapter.free_gpu_mib() == 812


def test_free_gpu_mib_is_none_without_nvidia_smi(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def missing(*args: Dynamic, **kwargs: Dynamic) -> None:
        raise FileNotFoundError

    monkeypatch.setattr(adapter.subprocess, "run", missing)
    assert adapter.free_gpu_mib() is None


def test_log_callback_outlives_the_model(env: ModelSettings) -> None:
    # llama.cpp keeps a raw pointer to it and logs while the model is being freed.
    model = load(env)
    fake: Dynamic = sys.modules["llama_cpp"]
    callback = weakref.ref(fake.log_callback)
    fake.log_callback = None
    del model
    FakeLlama.created.clear()
    gc.collect()
    assert callback() is not None
