"""Whole-GPU memory sampler for tests (ydk:nfr:models/gpu-memory).

Peak of nvidia-smi memory.used, sampled every 100 ms, as in docs/research/models.md.
Reusable by the practice-verse harness.
"""

import subprocess
import threading
from types import TracebackType
from typing import Self


class GpuMemorySampler:
    """Context manager: samples memory.used (MiB) until exit; read `.peak`."""

    def __init__(self, interval_ms: int = 100) -> None:
        self._interval_ms = interval_ms
        self._proc: subprocess.Popen[str] | None = None
        self._thread: threading.Thread | None = None
        self.peak = 0
        self.last = 0

    def __enter__(self) -> Self:
        self._proc = subprocess.Popen(
            [
                "nvidia-smi",
                "--query-gpu=memory.used",
                "--format=csv,noheader,nounits",
                "-lms",
                str(self._interval_ms),
            ],
            stdout=subprocess.PIPE,
            text=True,
        )
        assert self._proc.stdout is not None
        first = self._proc.stdout.readline()
        self.last = self.peak = int(first)
        self._thread = threading.Thread(target=self._read, daemon=True)
        self._thread.start()
        return self

    def _read(self) -> None:
        assert self._proc is not None
        assert self._proc.stdout is not None
        for line in self._proc.stdout:
            self.last = int(line)
            self.peak = max(self.peak, self.last)

    def reset(self) -> None:
        """Start a new peak from the latest reading."""
        self.peak = self.last

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        if self._proc is not None:
            self._proc.terminate()
            self._proc.wait()
        if self._thread is not None:
            self._thread.join(timeout=2)
