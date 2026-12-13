"""The practice-verse harness on the invented fixture with stubs (runs in CI).

ydk:test:translator/practice-verse.e2e is opt-in; this proves its harness prints
numbers only, without a GPU or models.
"""

import json
import logging
import os
import re
import subprocess
import sys
import warnings
from collections.abc import Callable, Mapping
from pathlib import Path
from types import TracebackType
from typing import Self

import pytest
import test_translate_e2e as e2e
from practice_harness import (
    RATINGS_ENV,
    SECTION_ENV,
    SONG_ENV,
    decision,
    run_verse,
)

import vocalign.cli
from vocalign.phonology import ToolName
from vocalign.translator.entities import UNUSABLE_REASONS

TESTS = Path(__file__).parent
ENV = {SONG_ENV: e2e.SONG, SECTION_ENV: "verse"}
stubs = e2e.stubs  # the translate command's stub models, as a fixture here
NUMERIC_LINE = re.compile(r"^([a-z_]+): \d+(\.\d+)?$")
RUN_FIELDS = {
    "run_folder",
    "pass_share",
    "passing_lines",
    "candidate_lines",
    *(f"unusable_{reason}" for reason in UNUSABLE_REASONS),
    "repair_tried",
    "repair_rescued",
    "flagged",
    "suspect_reversed",
    "suspect_lost",
    "seconds",
    "seconds_limit",
    *(f"seconds_{p}" for p in ("drafts", "scoring", "repair", "picking", "final")),
    "peak_mib",
    "peak_mib_limit",
}
DECISION_FIELDS = {
    "lines",
    "singable_unedited",
    "would_play",
    "passes",
    "sample_size",
    "unnatural_count",
    "unnatural_mean_penalty",
    "other_count",
    "other_mean_penalty",
}


class FakeSampler:
    """Stands in for nvidia-smi."""

    peak = 4321

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        return None


def numbers(capsys: pytest.CaptureFixture[str], fields: set[str]) -> dict[str, float]:
    """The printed values, after checking that every line is a known number."""
    captured = capsys.readouterr()
    assert captured.err == ""
    found: dict[str, float] = {}
    for line in captured.out.splitlines():
        match = NUMERIC_LINE.match(line)
        assert match, line
        assert match[1] in fields, line
        found[match[1]] = float(line.split(": ")[1])
    return found


def filled_ratings(runs: Path, path: Path) -> str:
    """The stub run's template, rated, with the first line marked unnatural."""
    [template] = runs.glob("*/ratings.json")
    data = json.loads(template.read_text(encoding="utf-8"))
    data["rater"] = "tester"
    data["sections"][0]["would_play_to_friends"] = True
    data["sections"][0]["lines"][0].update(bad=True, reasons=["unnatural"])
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return str(path)


@pytest.mark.usefixtures("stubs")
def test_run_prints_numbers_only(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    runs = tmp_path / "data" / "runs"

    run_verse(ENV, runs, sampler=FakeSampler)

    found = numbers(capsys, RUN_FIELDS)
    assert found.keys() == RUN_FIELDS
    assert found["candidate_lines"] > 0
    assert found["seconds_limit"] == 600
    assert found["peak_mib"] == 4321
    assert found["peak_mib_limit"] == 5300
    assert found["suspect_lost"] == 1
    assert found["flagged"] == 1
    [run] = runs.iterdir()
    assert float(run.name) == found["run_folder"]


@pytest.mark.usefixtures("stubs")
def test_decision_prints_numbers_only(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    runs = tmp_path / "runs"
    run_verse(ENV, runs, sampler=FakeSampler)
    ratings = filled_ratings(runs, tmp_path / "r.json")
    capsys.readouterr()

    decision({**ENV, RATINGS_ENV: ratings}, runs)

    found = numbers(capsys, DECISION_FIELDS)
    assert found.keys() == DECISION_FIELDS
    assert (found["lines"], found["would_play"]) == (3, 1)
    assert (found["unnatural_count"], found["other_count"]) == (1, 2)
    assert found["sample_size"] == 3
    assert found["unnatural_mean_penalty"] > 0


@pytest.mark.parametrize(
    ("case", "env", "missing"),
    [
        (run_verse, {}, SONG_ENV),
        (run_verse, {SONG_ENV: "x"}, SECTION_ENV),
        (decision, ENV, RATINGS_ENV),
    ],
)
def test_unset_env_skips_with_the_reason(
    case: Callable[[Mapping[str, str], Path], None],
    env: Mapping[str, str],
    missing: str,
    tmp_path: Path,
) -> None:
    with pytest.raises(pytest.skip.Exception, match=missing):
        case(env, tmp_path)


@pytest.mark.usefixtures("stubs")
def test_a_failed_translate_shows_only_its_code(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def boom(_name: str) -> None:
        raise RuntimeError(f"secret {e2e.HOUSE}")

    monkeypatch.setattr(vocalign.cli, "make_sound_tool", boom)

    with pytest.raises(pytest.fail.Exception) as failed:
        run_verse(ENV, tmp_path, sampler=FakeSampler)

    assert str(failed.value) == "translate failed: exit 1 INTERNAL"
    assert capsys.readouterr() == ("", "")


class Panic(BaseException):
    """Like a native library's panic: not an Exception."""


@pytest.mark.usefixtures("stubs")
def test_a_panic_outside_exception_shows_only_its_type(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def panic(_name: str) -> None:
        raise Panic(f"secret {e2e.HOUSE}")

    monkeypatch.setattr(vocalign.cli, "make_sound_tool", panic)

    with pytest.raises(pytest.fail.Exception) as failed:
        run_verse(ENV, tmp_path, sampler=FakeSampler)

    assert str(failed.value) == "harness error: Panic"


@pytest.mark.usefixtures("stubs")
def test_warnings_logs_and_native_writes_are_dropped(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capfd: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
    recwarn: pytest.WarningsRecorder,
) -> None:
    make = vocalign.cli.make_sound_tool

    def noisy(name: ToolName) -> object:
        warnings.warn("secret warning", stacklevel=1)
        logging.getLogger("lib").error("secret log")
        os.write(1, b"secret native out")
        os.write(2, b"secret native err")
        return make(name)

    monkeypatch.setattr(vocalign.cli, "make_sound_tool", noisy)

    run_verse(ENV, tmp_path, sampler=FakeSampler)

    captured = capfd.readouterr()
    assert "secret" not in captured.out + captured.err + caplog.text
    assert "pass_share: " in captured.out
    assert not recwarn.list
    assert logging.root.manager.disable == logging.NOTSET


def test_an_error_in_the_harness_shows_only_its_type(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ratings = tmp_path / "secret-words.json"
    ratings.write_text('{"secret": "words"}', encoding="utf-8")

    with pytest.raises(pytest.fail.Exception) as failed:
        decision({**ENV, RATINGS_ENV: str(ratings)}, tmp_path)

    assert str(failed.value) == "harness error: RatingsInvalid"
    assert capsys.readouterr() == ("", "")


@pytest.mark.usefixtures("stubs")
def test_unfilled_ratings_fail(tmp_path: Path) -> None:
    run_verse(ENV, tmp_path, sampler=FakeSampler)
    [template] = tmp_path.glob("*/ratings.json")

    with pytest.raises(pytest.fail.Exception, match="would_play_to_friends"):
        decision({**ENV, RATINGS_ENV: str(template)}, tmp_path)


def test_marker_is_deselected_by_default() -> None:
    command = [sys.executable, "-m", "pytest", "--collect-only", "-q"]
    result = subprocess.run(
        [*command, "-p", "no:cacheprovider", str(TESTS / "test_practice_verse.py")],
        capture_output=True,
        check=False,
        text=True,
        cwd=TESTS.parent,
    )

    assert "2 deselected" in result.stdout
