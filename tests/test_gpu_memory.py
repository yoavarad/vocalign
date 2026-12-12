import io
import subprocess
from typing import Any

import gpu_memory
import pytest

Dynamic = Any  # a llama.cpp object or call result with no stubs


class FakeProc:
    def __init__(self, lines: list[str]) -> None:
        self.stdout = io.StringIO("".join(f"{n}\n" for n in lines))
        self.terminated = False

    def terminate(self) -> None:
        self.terminated = True

    def wait(self) -> None:
        pass


def test_sampler_keeps_the_peak(monkeypatch: pytest.MonkeyPatch) -> None:
    proc = FakeProc(["100", "4500", "300"])
    seen: dict[str, Dynamic] = {}

    def popen(cmd: list[str], **kwargs: Dynamic) -> FakeProc:
        seen["cmd"] = cmd
        return proc

    monkeypatch.setattr(subprocess, "Popen", popen)
    with gpu_memory.GpuMemorySampler() as sampler:
        assert sampler._thread is not None
        sampler._thread.join(timeout=2)
        assert sampler.peak == 4500
        assert sampler.last == 300
        sampler.reset()
        assert sampler.peak == 300
    assert proc.terminated
    assert "memory.used" in " ".join(seen["cmd"])
    assert seen["cmd"][-2:] == ["-lms", "100"]
