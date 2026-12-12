"""The llama-cpp-python adapter behind ydk:contract:models/LocalModel.

The only module that imports llama_cpp, and only inside load(). Setup and the
numbers behind these choices: docs/research/models.md and ydk:lib:models/llama-cpp.
"""

import ctypes
import importlib
import os
import re
import subprocess
import sys
import sysconfig
from pathlib import Path
from typing import Any, Self

import numpy as np

from vocalign.errors import ModelUnavailable
from vocalign.models.local_model import GeneratedText
from vocalign.models.settings import LIB_ENV, SETUP_HINT, ModelSettings, Sampling

Dynamic = Any  # a llama.cpp object or call result with no stubs

MODEL_NAME = "dicta-il/dictalm2.0-instruct-GGUF dictalm2.0-instruct.Q4_K_M.gguf"
REVISION = "9ed3346a1440643825287abf86e28800005ec9b3"
PINNED_BYTES = 4_374_991_808

# What llama.cpp and its bindings raise when a load or a call fails.
_LLAMA_ERRORS = (ValueError, RuntimeError, OSError, TypeError, KeyError, IndexError)
_OFFLOADED = re.compile(rb"offloaded (\d+)/(\d+) layers to GPU")
_OUT_OF_MEMORY = re.compile(
    r"out of memory|failed to alloc|alloc\w* fail|llama_context", re.IGNORECASE
)


def instruct_prompt(message: str) -> str:
    """Wrap a message in DictaLM 2.0's instruct format (as in the step 0 spike)."""
    return f"[INST] {message} [/INST]\n"


def free_gpu_mib() -> int | None:
    """Free GPU memory in MiB from nvidia-smi, or None when it cannot be read."""
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
        return int(result.stdout.splitlines()[0])
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return None


def _add_cuda_dll_dirs() -> None:
    """Make the CUDA DLLs from the nvidia-* wheels findable (Windows)."""
    nvidia = Path(sysconfig.get_paths()["purelib"]) / "nvidia"
    for folder in nvidia.glob("*/bin/x86_64"):
        os.environ["PATH"] = str(folder) + os.pathsep + os.environ["PATH"]
        if hasattr(os, "add_dll_directory"):
            os.add_dll_directory(str(folder))


def _load_backends(lib_dir: Path) -> None:
    """Load the b12387 CPU and CUDA backends (the wheel's own CPU library crashes)."""
    name = "ggml.dll" if sys.platform == "win32" else "libggml.so"
    if sys.platform == "win32":
        ggml = ctypes.CDLL(str(lib_dir / name), winmode=0)
    else:
        ggml = ctypes.CDLL(str(lib_dir / name))
    ggml.ggml_backend_load_all_from_path(str(lib_dir).encode())


def _keep_forever(callback: object) -> None:
    """Never free the log callback.

    llama.cpp keeps a raw pointer to it and logs while the model is being freed,
    also at interpreter exit, so a freed callback crashes the process.
    """
    ctypes.pythonapi.Py_IncRef(ctypes.py_object(callback))


def _runtime_error(exc: Exception) -> ModelUnavailable:
    return ModelUnavailable(f"runtime error: {exc}", SETUP_HINT)


class LlamaCppModel:
    """DictaLM 2.0 7B Q4_K_M on the GPU through llama-cpp-python."""

    def __init__(
        self,
        llm: Dynamic,
        runtime: str,
        size: int,
        offloaded: tuple[int, int] | None,
    ) -> None:
        self._llm = llm
        self._runtime = runtime
        self._size = size
        self.offloaded_layers = offloaded

    @classmethod
    def load(cls, settings: ModelSettings) -> Self:
        """Load the model on the GPU; raises ModelUnavailable, no CPU fallback."""
        size = _check_model_file(settings.llm_path)
        if not settings.llama_lib_path.is_dir():
            raise ModelUnavailable(
                f"{LIB_ENV} is not a folder: {settings.llama_lib_path}", SETUP_HINT
            )
        os.environ[LIB_ENV] = str(settings.llama_lib_path)
        _add_cuda_dll_dirs()
        llama_cpp = _import_llama_cpp()
        try:
            _load_backends(settings.llama_lib_path)
        except (OSError, AttributeError) as exc:
            raise ModelUnavailable(
                f"cannot load the libraries from {LIB_ENV}: {exc}", SETUP_HINT
            ) from None
        if not llama_cpp.llama_supports_gpu_offload():
            raise ModelUnavailable(
                "this llama-cpp-python build has no GPU support", SETUP_HINT
            )

        captured: list[tuple[int, int]] = []

        def on_log(level: int, text: bytes, user_data: Dynamic) -> None:
            found = _OFFLOADED.search(text or b"")
            if found:
                captured.append((int(found.group(1)), int(found.group(2))))

        callback = llama_cpp.llama_log_callback(on_log)
        _keep_forever(callback)
        llama_cpp.llama_log_set(callback, None)
        try:
            llm = llama_cpp.Llama(
                model_path=str(settings.llm_path),
                n_gpu_layers=-1,
                n_ctx=settings.context_tokens,
                logits_all=True,
                verbose=True,
            )
        except _LLAMA_ERRORS as exc:
            raise _load_error(exc) from None
        offloaded = captured[-1] if captured else None
        if offloaded and offloaded[0] < offloaded[1]:
            raise ModelUnavailable(
                f"only {offloaded[0]} of {offloaded[1]} layers fit on the GPU, "
                "no CPU fallback",
                SETUP_HINT,
                free_gpu_mib(),
            )
        runtime = f"llama-cpp-python {llama_cpp.__version__}"
        return cls(llm, runtime, size, offloaded)

    def generate(self, prompt: str, sampling: Sampling) -> GeneratedText:
        """Complete the prompt; the result says whether it was cut off at max_tokens."""
        try:
            self._llm.reset()
            tokens = self._llm.tokenize(
                prompt.encode("utf-8"), add_bos=True, special=True
            )
            response = self._llm.create_completion(
                tokens,
                max_tokens=sampling.max_tokens,
                temperature=sampling.temperature,
                top_p=sampling.top_p,
                top_k=sampling.top_k,
                min_p=sampling.min_p,
                seed=sampling.seed,
            )
            choice = response["choices"][0]
            return GeneratedText(
                choice["text"].strip(), choice["finish_reason"] == "length"
            )
        except _LLAMA_ERRORS as exc:
            raise _runtime_error(exc) from None

    def token_logprobs(self, text: str) -> list[float]:
        """Log-probability of each token after BOS, from one forward pass."""
        try:
            tokens = self._llm.tokenize(
                text.encode("utf-8"), add_bos=True, special=False
            )
            if len(tokens) < 2:
                return []
            self._llm.reset()
            self._llm.eval(tokens)
            # Row i holds the logits that predict token i + 1.
            rows = np.asarray(self._llm.scores[: len(tokens) - 1], dtype=np.float64)
            peak = rows.max(axis=1)
            log_total = peak + np.log(np.exp(rows - peak[:, None]).sum(axis=1))
            return [
                float(rows[i, token] - log_total[i])
                for i, token in enumerate(tokens[1:])
            ]
        except _LLAMA_ERRORS as exc:
            raise _runtime_error(exc) from None

    def describe(self) -> dict[str, str | int]:
        """Model, revision, bytes and runtime, for the run log."""
        return {
            "model": MODEL_NAME,
            "revision": REVISION,
            "bytes": self._size,
            "runtime": self._runtime,
        }


def _check_model_file(path: Path) -> int:
    if not path.is_file():
        raise ModelUnavailable(f"model file missing: {path}", SETUP_HINT)
    size = path.stat().st_size
    if size != PINNED_BYTES:
        raise ModelUnavailable(
            f"model file has wrong size ({size} bytes, expected {PINNED_BYTES}): "
            f"{path}",
            SETUP_HINT,
        )
    return size


def _import_llama_cpp() -> Dynamic:
    try:
        return importlib.import_module("llama_cpp")
    except ImportError:
        raise ModelUnavailable(
            "package llama-cpp-python is not installed", SETUP_HINT
        ) from None
    except (OSError, RuntimeError) as exc:
        raise ModelUnavailable(
            f"cannot load the libraries from {LIB_ENV}: {exc}", SETUP_HINT
        ) from None


def _load_error(exc: Exception) -> ModelUnavailable:
    if _OUT_OF_MEMORY.search(str(exc)):
        return ModelUnavailable(
            f"out of GPU memory ({exc})",
            "close other GPU programs, or lower the context size",
            free_gpu_mib(),
        )
    return _runtime_error(exc)
