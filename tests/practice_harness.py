"""The practice-verse harness behind tests/test_practice_verse.py.

Privacy (hard rule): the song, drafts, ratings and run logs hold lyrics. Only
`name: number` lines are printed. What `vocalign translate` writes to the
streams is discarded, and an error shows only its type or exit code, never its
message.
"""

import contextlib
import io
import json
import logging
import os
import re
import sys
import warnings
from collections.abc import Callable, Generator, Mapping
from contextlib import AbstractContextManager
from datetime import UTC, datetime
from pathlib import Path
from types import TracebackType
from typing import Protocol

import pytest
from gpu_memory import GpuMemorySampler

from vocalign.cli import main
from vocalign.ratings.store import load, summarize
from vocalign.translator.entities import UNUSABLE_REASONS

RUNS_DIR = Path(__file__).parents[1] / "data" / "runs"
SONG_ENV = "VOCALIGN_PRACTICE_SONG"
SECTION_ENV = "VOCALIGN_PRACTICE_SECTION"
RATINGS_ENV = "VOCALIGN_PRACTICE_RATINGS"
SECONDS_LIMIT = 600  # ydk:nfr:translator/verse-time
PEAK_MIB_LIMIT = 5300  # ydk:nfr:models/gpu-memory
PHASES = ("drafts", "scoring", "repair", "picking", "final")


class Sampler(Protocol):
    """What the harness reads from GpuMemorySampler."""

    @property
    def peak(self) -> int:
        """Peak memory.used in MiB."""
        ...


def run_verse(
    env: Mapping[str, str],
    runs_dir: Path,
    sampler: Callable[[], AbstractContextManager[Sampler]] = GpuMemorySampler,
) -> None:
    """Translate the section with the defaults and print the run's numbers."""
    _require(env, SONG_ENV, SECTION_ENV)
    with _Private():
        _run(env[SONG_ENV], env[SECTION_ENV], runs_dir, sampler)


def decision(env: Mapping[str, str], runs_dir: Path) -> None:
    """Print the decision-point numbers from the filled ratings file."""
    _require(env, SONG_ENV, SECTION_ENV, RATINGS_ENV)
    with _Private():
        _decide(env[SECTION_ENV], Path(env[RATINGS_ENV]), runs_dir)


def _require(env: Mapping[str, str], *names: str) -> None:
    missing = [name for name in names if not env.get(name)]
    if missing:
        pytest.skip(f"practice run: set {', '.join(missing)}")


class _Private:
    """An exception inside fails the test with its type name only."""

    def __enter__(self) -> None:
        return None

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        # pytest's own outcomes and Ctrl-C pass; anything else, a native
        # library's panic included, is replaced.
        passing = (
            KeyboardInterrupt,
            pytest.skip.Exception,
            pytest.fail.Exception,
            pytest.exit.Exception,
        )
        if exc_type is not None and not issubclass(exc_type, passing):
            # No traceback or chain: the message could quote lyrics.
            message = f"harness error: {exc_type.__name__}"
            raise pytest.fail.Exception(message, pytrace=False) from None


@contextlib.contextmanager
def _quiet(errors: io.StringIO) -> Generator[None]:
    """Drop everything the command says; sys.stderr text is kept in errors.

    Covers warnings, log records and native writes to file descriptors 1 and 2,
    which pytest or the terminal would otherwise show.
    """
    sys.stdout.flush()
    sys.stderr.flush()
    saved = [os.dup(1), os.dup(2)]
    disabled = logging.root.manager.disable
    try:
        with open(os.devnull, "w") as null:
            os.dup2(null.fileno(), 1)
            os.dup2(null.fileno(), 2)
        logging.disable(logging.CRITICAL)
        with (
            warnings.catch_warnings(),
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(errors),
        ):
            warnings.simplefilter("ignore")
            yield
    finally:
        logging.disable(disabled)
        for fd, copy in enumerate(saved, start=1):
            os.dup2(copy, fd)
            os.close(copy)


def _emit(name: str, value: float) -> None:
    text = f"{value:.4f}" if isinstance(value, float) else f"{value:d}"
    print(f"{name}: {text}", flush=True)


def _run(
    song: str,
    section: str,
    runs_dir: Path,
    sampler: Callable[[], AbstractContextManager[Sampler]],
) -> None:
    runs_dir.mkdir(parents=True, exist_ok=True)
    folder = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
    out = runs_dir / folder
    errors = io.StringIO()
    with sampler() as memory, _quiet(errors):
        code = main(["translate", song, "--section", section, "--out-dir", str(out)])
    if code != 0:
        found = re.search(r"^error: ([A-Z_]+)", errors.getvalue(), re.MULTILINE)
        pytest.fail(
            f"translate failed: exit {code} {found[1] if found else ''}".rstrip(),
            pytrace=False,
        )
    log = json.loads((out / "run-log.json").read_text(encoding="utf-8"))
    [section_log] = log["sections"]
    _emit("run_folder", int(folder))
    _emit("pass_share", float(section_log["pass_share"]))
    _emit("passing_lines", section_log["passing_lines"])
    _emit("candidate_lines", section_log["candidate_lines"])
    for reason in UNUSABLE_REASONS:
        _emit(f"unusable_{reason}", section_log["drafts"]["unusable"].get(reason, 0))
    _emit("repair_tried", section_log["repair_tried"])
    _emit("repair_rescued", section_log["repair_rescued"])
    _emit("flagged", sum(line["flagged"] for line in section_log["lines"]))
    story = section_log["story"]
    if story is not None:
        for kind in ("reversed", "lost"):
            _emit(f"suspect_{kind}", int(kind in story["suspect"]))
    _emit("seconds", float(log["seconds"]))
    _emit("seconds_limit", SECONDS_LIMIT)
    for phase in PHASES:
        _emit(f"seconds_{phase}", float(section_log["seconds"][phase]))
    _emit("peak_mib", memory.peak)
    _emit("peak_mib_limit", PEAK_MIB_LIMIT)


def _decide(section: str, ratings_path: Path, runs_dir: Path) -> None:
    ratings = load(ratings_path)
    summary = summarize(ratings, section)
    rated = next(s for s in ratings.sections if s.section_id == section)
    if rated.would_play_to_friends is None:
        pytest.fail("ratings not filled: would_play_to_friends is unset", pytrace=False)
    penalties = _penalties(ratings.run_id, section, runs_dir)
    groups: dict[str, list[float]] = {"unnatural": [], "other": []}
    for line in rated.lines:
        if line.line_id in penalties:
            group = "unnatural" if "unnatural" in line.reasons else "other"
            groups[group].append(penalties[line.line_id])
    for name, value in summary.items():
        _emit(name, int(value))
    _emit("sample_size", sum(map(len, groups.values())))
    for group, values in groups.items():
        _emit(f"{group}_count", len(values))
        if values:
            _emit(f"{group}_mean_penalty", sum(values) / len(values))


def _penalties(run_id: str, section: str, runs_dir: Path) -> dict[str, float]:
    """Naturalness penalty per picked line, from the run log of the rated run."""
    for path in sorted(runs_dir.glob("*/run-log.json")):
        log = json.loads(path.read_text(encoding="utf-8"))
        if log["run_id"] != run_id:
            continue
        return {
            line["line_id"]: line["picked"]["score"]["soft"]["naturalness"]
            for found in log["sections"]
            if found["section_id"] == section
            for line in found["lines"]
            if line["picked"] is not None
        }
    pytest.fail("no run log for these ratings under the runs folder", pytrace=False)
