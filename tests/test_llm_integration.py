"""ydk:test:models/llama-cpp.integration: the real 7B on the GPU.

Opt-in (`uv run pytest -m llm`); skipped when VOCALIGN_LLM_MODEL or
LLAMA_CPP_LIB_PATH is unset or wrong. Never run in CI. Prompts are invented.
"""

import os
from pathlib import Path

import pytest
from gpu_memory import GpuMemorySampler

from vocalign.models import ModelSettings, Sampling
from vocalign.models.llama_cpp_adapter import LlamaCppModel, instruct_prompt

_model = os.environ.get("VOCALIGN_LLM_MODEL", "")
_libs = os.environ.get("LLAMA_CPP_LIB_PATH", "")

pytestmark = [
    pytest.mark.llm,
    pytest.mark.skipif(
        not (_model and Path(_model).is_file() and _libs and Path(_libs).is_dir()),
        reason=(
            "language model not installed: set VOCALIGN_LLM_MODEL to the GGUF file "
            "and LLAMA_CPP_LIB_PATH to the llama.cpp b12387 folder"
        ),
    ),
]

PROMPT = instruct_prompt("כתוב שורה קצרה על גשם.")
LINES = ["הגשם יורד בחורף", "החתול ישן על הכיסא"]


@pytest.fixture(scope="module")
def model() -> LlamaCppModel:
    return LlamaCppModel.load(ModelSettings.from_env(os.environ))


def test_loads(model: LlamaCppModel) -> None:
    assert model.offloaded_layers == (33, 33)


def test_repeatable(model: LlamaCppModel) -> None:
    sampling = Sampling(max_tokens=24, seed=7)
    assert model.generate(PROMPT, sampling) == model.generate(PROMPT, sampling)


def test_logprobs(model: LlamaCppModel) -> None:
    first = model.token_logprobs(LINES[0])
    second = model.token_logprobs(LINES[0])
    assert first
    assert all(v <= 0 for v in first)
    assert first == pytest.approx(second, abs=1e-4)


def test_gpu_memory(model: LlamaCppModel) -> None:
    sampling = Sampling(max_tokens=48, seed=3)
    with GpuMemorySampler() as sampler:
        for i in range(5):
            draft = model.generate(PROMPT, sampling.model_copy(update={"seed": i}))
            model.generate(
                instruct_prompt(f"Translate to English: {draft}"),
                sampling.model_copy(update={"temperature": 0}),
            )
        peak = sampler.peak
    print(f"peak GPU memory: {peak} MiB")
    assert peak <= 5300
