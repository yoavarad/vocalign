"""ydk:test:phonology/renikud.integration: the real ReNikud model on the CPU.

Opt-in (`uv run pytest -m renikud`); skipped when VOCALIGN_RENIKUD_MODEL does not
name a model file. Never run in CI. Lines are invented, generic words only.
"""

import os
import statistics
import time
from pathlib import Path

import pytest

from vocalign.phonology import Phonology
from vocalign.phonology.renikud import MODEL_ENV, RenikudTool
from vocalign.phonology.syllables import STRESS

GLOTTAL_STOP = chr(0x0294)

_model = os.environ.get(MODEL_ENV, "")

pytestmark = [
    pytest.mark.renikud,
    pytest.mark.skipif(
        not (_model and Path(_model).is_file()),
        reason=f"ReNikud model not installed: set {MODEL_ENV} to model.onnx",
    ),
]

LINES = [
    "הכלב רץ בגן",
    "אני אוהב לחם חם",
    "השמש עולה בבוקר",
    "הילדים משחקים בחוץ",
    "יש לנו בית קטן",
    "הספר מונח על השולחן",
    "אנחנו הולכים לים",
    "הגשם יורד בחורף",
    "היא שותה כוס מים",
    "החתול ישן על הכיסא",
]


@pytest.fixture(scope="module")
def tool() -> RenikudTool:
    return RenikudTool()


def test_known_word(tool: RenikudTool) -> None:
    assert tool.phonemize_line("שלום") == f"ʃal{STRESS}om"


def test_context_effect(tool: RenikudTool) -> None:
    """Step 0: the neighbour drops a vowel; why overrides exist."""
    sounds = Phonology(tool).analyze_line("שלום עולם")

    assert sounds.tool_output == f"ʃl{STRESS}om {GLOTTAL_STOP}ol{STRESS}am"


def test_cpu_only(tool: RenikudTool) -> None:
    assert tool.execution_providers() == ["CPUExecutionProvider"]


def test_latency(tool: RenikudTool) -> None:
    """ydk:nfr:phonology/cpu-latency: mean <= 0.15 s, P95 <= 0.3 s per line."""
    phonology = Phonology(tool)
    phonology.analyze_line(LINES[0])
    seconds = []
    for line in LINES:
        start = time.perf_counter()
        phonology.analyze_line(line)
        seconds.append(time.perf_counter() - start)
    mean = statistics.mean(seconds)
    p95 = statistics.quantiles(seconds, n=20, method="inclusive")[-1]
    print(
        f"renikud latency over {len(seconds)} lines: mean {mean:.4f} s, P95 {p95:.4f} s"
    )

    assert mean <= 0.15
    assert p95 <= 0.3
