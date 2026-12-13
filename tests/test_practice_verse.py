"""ydk:test:translator/practice-verse.e2e: the step 2 checkpoint run, by hand.

Opt-in (`uv run pytest -m practice`), never run in CI. Needs all real models and
a GPU. Set VOCALIGN_PRACTICE_SONG to the song model and VOCALIGN_PRACTICE_SECTION
to the section id; after singing, set VOCALIGN_PRACTICE_RATINGS to the filled
ratings file and run `-m practice -k decision`. Prints numbers only and writes
only under data/runs/.
"""

import os

import pytest
from practice_harness import RUNS_DIR, decision, run_verse

pytestmark = pytest.mark.practice


def test_run(capsys: pytest.CaptureFixture[str]) -> None:
    with capsys.disabled():
        print()
        run_verse(os.environ, RUNS_DIR)


def test_decision(capsys: pytest.CaptureFixture[str]) -> None:
    with capsys.disabled():
        print()
        decision(os.environ, RUNS_DIR)
