"""ydk:test:cli/translate.e2e: the translate command end to end, in-process.

Invented fixture song with generic words (tests/fixtures/e2e/song.json). The
local-5a translator runs on a stub LocalModel with canned outputs; the soft
scorer is the real SoftScorer on stub story models; the sound tool is a stub.
Everything else is real: song store, pipeline, scorer, picker and ratings store.
Hebrew is written with escapes so the test source holds no Hebrew letters.
"""

import hashlib
import json
import socket
from collections.abc import Sequence
from pathlib import Path
from typing import Self

import pytest

import vocalign.cli
from vocalign.cli import main
from vocalign.models import GeneratedText, LocalModel, ModelSettings, Sampling
from vocalign.models.settings import LLM_ENV
from vocalign.phonology import ToolName
from vocalign.softscore import NliProbabilities, SoftScorer

FIXTURES = Path(__file__).parent / "fixtures"
SONG = str(FIXTURES / "e2e" / "song.json")
EXPECTED = FIXTURES / "translate" / "expected_report.json"
STRESS = chr(0x02C8)
OUTPUTS = ["draft.json", "report.json", "run-log.json", "ratings.json"]


def hebrew(*codes: int) -> str:
    """Hebrew text from code points, so this file holds no Hebrew letters."""
    return "".join(map(chr, codes))


HOUSE = hebrew(0x5D1, 0x5D9, 0x5EA)
BIG = hebrew(0x5D2, 0x5D3, 0x5D5, 0x5DC)
DAY = hebrew(0x5D9, 0x5D5, 0x5DD)
GOOD = hebrew(0x5D8, 0x5D5, 0x5D1)
SEA = hebrew(0x5D9, 0x5DD)
HOT = hebrew(0x5D7, 0x5DD)
BLUE = hebrew(0x5DB, 0x5D7, 0x5D5, 0x5DC)
LIGHT = hebrew(0x5D0, 0x5D5, 0x5E8)

# Hand-written phonemes per generic word; ' is the stress mark.
WORDS = {
    HOUSE: "b'ajit",
    BIG: "gad'ol",
    DAY: "j'om",
    GOOD: "t'ov",
    SEA: "j'am",
    HOT: "x'am",
    BLUE: "kax'ol",
    LIGHT: "'or",
}

# Canned whole-section drafts by seed (section 0, so draft i has seed i).
DRAFTS = {
    0: f"1. {HOUSE} {BIG}\n2. {DAY} {GOOD}\n3. {SEA} {HOT}",
    1: f"1. {HOUSE} {BIG}\n2. {BLUE}\n3. {SEA} {HOT}",
    2: f"1. home\n2. {DAY} {GOOD}\n3. {SEA} {HOT}",
    3: f"1. {HOUSE} {BIG}\n2. {DAY} {GOOD}",
}
BACK_LOST = "a big house\na blue day\nthe sea is cold"


class StubModel:
    """Stub LocalModel: canned drafts, repairs, back-translations and logprobs."""

    @classmethod
    def load(cls, settings: ModelSettings) -> Self:
        """Unused: the factory is patched."""
        raise NotImplementedError

    def generate(self, prompt: str, sampling: Sampling) -> GeneratedText:
        """Answer by prompt kind and seed."""
        if prompt.startswith("[INST] Translate these Hebrew"):
            lines = prompt.split("\n\n", 1)[1].split(" [/INST]")[0].splitlines()
            return GeneratedText("light" if len(lines) == 1 else BACK_LOST, False)
        if sampling.seed < 1000:
            return GeneratedText(DRAFTS.get(sampling.seed % 4, DRAFTS[0]), False)
        # Repair: odd attempts are unusable (Latin letters), even ones still fail.
        return GeneratedText("sea" if sampling.seed % 2 else f"{SEA} {HOT}", False)

    def token_logprobs(self, text: str) -> list[float]:
        """One fixed log-probability per word."""
        return [-0.5 - 0.25 * i for i, _ in enumerate(text.split())]

    def describe(self) -> dict[str, str | int]:
        """Stub description."""
        return {"model": "stub", "revision": "0", "bytes": 0, "runtime": "stub"}


class StubNli:
    """Stub NLI model: never a contradiction."""

    def probabilities(self, premise: str, hypothesis: str) -> NliProbabilities:
        """Fixed probabilities."""
        return NliProbabilities(0.1, 0.2, 0.7)


class StubEmbedding:
    """Stub embedding: a back-translation about a cold sea is orthogonal (lost)."""

    def embed(self, text: str) -> Sequence[float]:
        """A unit vector."""
        return [0.0, 1.0] if "cold" in text else [1.0, 0.0]


class StubTool:
    """Stub SoundTool: looks each word up; unknown words come back vowelless."""

    def name(self) -> ToolName:
        """Tool id."""
        return "renikud"

    def phonemize_line(self, text: str) -> str:
        """Answer with hand-written phonemes per word."""
        return " ".join(
            WORDS.get(word, "xx").replace("'", STRESS) for word in text.split()
        )


@pytest.fixture
def stubs(monkeypatch: pytest.MonkeyPatch) -> None:
    def soft(model: LocalModel) -> SoftScorer:
        return SoftScorer(model, StubNli(), StubEmbedding())

    monkeypatch.setattr(vocalign.cli, "load_language_model", StubModel)
    monkeypatch.setattr(vocalign.cli, "load_soft_scorer", soft)
    monkeypatch.setattr(vocalign.cli, "make_sound_tool", lambda _name: StubTool())


def translate(out: Path, *extra: str) -> int:
    return main(
        ["translate", SONG, "--section", "verse", "--out-dir", str(out), *extra]
    )


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


# --- ydk:test:cli/translate.e2e cases ---


@pytest.mark.usefixtures("stubs")
def test_happy_path_writes_four_files_and_the_expected_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "run"

    assert translate(out, "--drafts", "4") == 0

    assert sorted(p.name for p in out.iterdir()) == sorted(OUTPUTS)
    assert (out / "report.json").read_bytes() == EXPECTED.read_bytes()
    assert capsys.readouterr().out == ""


def test_expected_report_is_a_mixed_result() -> None:
    """Guard the golden file: passing, a flagged failing line, soft scores filled."""
    report = read(EXPECTED)
    statuses = {line["line_id"]: line["status"] for line in report["lines"]}
    assert statuses == {"v-l1": "pass", "v-l2": "pass", "v-l3": "fail", "c-l1": "pass"}
    assert all(
        isinstance(line["soft"]["story"], float)
        and isinstance(line["soft"]["naturalness"], float)
        for line in report["lines"]
        if line["section_id"] == "verse"
    )


@pytest.mark.usefixtures("stubs")
def test_score_command_agrees_on_hard_rule_results(
    tmp_path: Path, capsysbinary: pytest.CaptureFixture[bytes]
) -> None:
    out = tmp_path / "run"
    assert translate(out, "--drafts", "4") == 0
    capsysbinary.readouterr()

    assert main(["score", SONG, str(out / "draft.json")]) == 0

    scored = json.loads(capsysbinary.readouterr().out.decode("utf-8"))
    report = read(out / "report.json")
    hard = ("line_id", "hebrew", "status", "syllable_count", "count_delta", "stress")
    assert [{k: line[k] for k in hard} for line in scored["lines"]] == [
        {k: line[k] for k in hard} for line in report["lines"]
    ]
    assert scored["counts"] == report["counts"]


@pytest.mark.usefixtures("stubs")
def test_draft_and_ratings_hold_the_delivered_lines(tmp_path: Path) -> None:
    out = tmp_path / "run"
    assert translate(out, "--drafts", "4", "--rater", "tester_1") == 0

    draft = read(out / "draft.json")
    assert draft["format_version"] == 1
    assert sorted(draft["lines"]) == ["v-l1", "v-l2", "v-l3"]
    ratings = read(out / "ratings.json")
    assert ratings["rater"] == "tester_1"
    assert ratings["run_id"] == read(out / "run-log.json")["run_id"]
    [section] = ratings["sections"]
    flagged = {line["line_id"]: line["flagged"] for line in section["lines"]}
    assert flagged == {"v-l1": False, "v-l2": False, "v-l3": True}


@pytest.mark.usefixtures("stubs")
def test_stderr_shows_phases_pass_share_flags_and_suspect_story(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert translate(tmp_path / "run", "--drafts", "4") == 0

    err = capsys.readouterr().err.splitlines()
    log = read(tmp_path / "run" / "run-log.json")
    [section] = log["sections"]
    assert err[:5] == [
        f"verse: {phase}"
        for phase in ("drafts", "scoring", "repair", "picking", "final")
    ]
    assert (
        f"verse: pass share {section['pass_share']} "
        f"({section['passing_lines']} of {section['candidate_lines']} candidate lines)"
    ) in err
    assert "verse: rescued 0 of 1 lines tried" in err
    assert any(
        line.startswith("verse: flagged v-l3: 1 syllable too few.") for line in err
    )
    assert (
        "verse: story suspect (lost); back-translation: "
        "a big house / a blue day / the sea is cold"
    ) in err


@pytest.mark.usefixtures("stubs")
def test_run_log_holds_model_preset_effort_seeds_and_song_hash(tmp_path: Path) -> None:
    out = tmp_path / "run"
    assert translate(out, "--drafts", "4", "--seed", "7") == 0

    log = read(out / "run-log.json")
    assert log["format_version"] == 1
    assert log["translator"] == "local-5a"
    assert log["model"]["model"] == "stub"
    assert {
        "nli_model",
        "nli_revision",
        "embedding_model",
        "embedding_revision",
    } <= set(log["model"])
    assert log["preset"]["name"] == "song-feel"
    assert log["effort"]["drafts"] == 4
    assert log["effort"]["seed"] == 7
    song_bytes = Path(SONG).read_bytes()
    assert log["song_sha256"] == hashlib.sha256(song_bytes).hexdigest()
    assert log["sections"][0]["drafts"]["requested"] == 4
    assert "english" not in (out / "run-log.json").read_text(encoding="utf-8")


@pytest.mark.usefixtures("stubs")
def test_without_drafts_the_run_log_shows_40_requested(tmp_path: Path) -> None:
    out = tmp_path / "run"
    assert translate(out) == 0

    log = read(out / "run-log.json")
    assert log["effort"]["drafts"] == 40
    assert [s["drafts"]["requested"] for s in log["sections"]] == [40]


@pytest.mark.usefixtures("stubs")
def test_empty_existing_out_dir_is_used(tmp_path: Path) -> None:
    assert translate(tmp_path, "--drafts", "4") == 0

    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(OUTPUTS)


@pytest.mark.usefixtures("stubs")
def test_dir_not_empty(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "ratings.json").write_text("filled", encoding="utf-8")

    assert translate(tmp_path, "--drafts", "4") == 2

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("error: OUTPUT_DIR_NOT_EMPTY")
    assert [p.name for p in tmp_path.iterdir()] == ["ratings.json"]
    assert (tmp_path / "ratings.json").read_text(encoding="utf-8") == "filled"


@pytest.mark.usefixtures("stubs")
def test_file_appearing_during_the_run_is_never_overwritten(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def intruding_tool(_name: str) -> StubTool:
        (tmp_path / "ratings.json").write_text("filled", encoding="utf-8")
        return StubTool()

    monkeypatch.setattr(vocalign.cli, "make_sound_tool", intruding_tool)

    assert translate(tmp_path, "--drafts", "4") == 2

    assert (
        capsys.readouterr()
        .err.splitlines()[-1]
        .startswith("error: OUTPUT_DIR_NOT_EMPTY")
    )
    assert [p.name for p in tmp_path.iterdir()] == ["ratings.json"]
    assert (tmp_path / "ratings.json").read_text(encoding="utf-8") == "filled"


@pytest.mark.usefixtures("stubs")
def test_out_dir_that_cannot_be_created(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "missing-parent" / "run"

    assert translate(out, "--drafts", "4") == 2

    err = capsys.readouterr().err
    assert err.startswith("error: OUTPUT_DIR_NOT_EMPTY")
    assert "cannot create" in err
    assert not out.parent.exists()


@pytest.mark.usefixtures("stubs")
def test_unknown_section(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "run"

    code = main(["translate", SONG, "--section", "nope", "--out-dir", str(out)])

    assert code == 2
    assert capsys.readouterr().err.startswith("error: SECTION_INVALID")
    assert not out.exists()


def test_model_missing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.delenv(LLM_ENV, raising=False)
    out = tmp_path / "run"

    assert translate(out, "--drafts", "4") == 4

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("error: MODEL_UNAVAILABLE")
    assert "uv sync --group translator" in captured.err
    assert not out.exists()


@pytest.mark.usefixtures("stubs")
def test_offline(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def refuse(*args: object, **kwargs: object) -> None:
        raise OSError("network use is not allowed")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)

    assert translate(tmp_path / "run", "--drafts", "4") == 0


# --- usage errors and failures after loading ---


@pytest.mark.usefixtures("stubs")
@pytest.mark.parametrize("drafts", ["0", "401", "many"])
def test_drafts_out_of_range_is_a_usage_error(drafts: str, tmp_path: Path) -> None:
    with pytest.raises(SystemExit) as exited:
        translate(tmp_path / "run", "--drafts", drafts)

    assert exited.value.code == 2
    assert not (tmp_path / "run").exists()


@pytest.mark.usefixtures("stubs")
@pytest.mark.parametrize(
    "argv",
    [
        ["--rater", "has space"],
        ["--rater", "x" * 21],
        ["--seed", "-1"],
    ],
)
def test_bad_rater_or_seed_is_a_usage_error(argv: list[str], tmp_path: Path) -> None:
    with pytest.raises(SystemExit) as exited:
        translate(tmp_path / "run", *argv)

    assert exited.value.code == 2
    assert not (tmp_path / "run").exists()


def test_section_is_required(tmp_path: Path) -> None:
    with pytest.raises(SystemExit) as exited:
        main(["translate", SONG, "--out-dir", str(tmp_path / "run")])

    assert exited.value.code == 2


@pytest.mark.usefixtures("stubs")
def test_unknown_translator_lists_the_names(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert translate(tmp_path / "run", "--translator", "nope") == 2

    err = capsys.readouterr().err
    assert err.startswith("error: UNKNOWN_TRANSLATOR")
    assert "local-5a" in err
    assert not (tmp_path / "run").exists()


@pytest.mark.usefixtures("stubs")
def test_failure_after_loading_writes_nothing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def boom(_name: str) -> StubTool:
        raise RuntimeError("boom")

    monkeypatch.setattr(vocalign.cli, "make_sound_tool", boom)
    out = tmp_path / "run"

    assert translate(out, "--drafts", "4") == 1

    assert capsys.readouterr().err == "error: INTERNAL: boom\n"
    assert not out.exists()
