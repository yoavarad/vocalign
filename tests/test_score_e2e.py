"""ydk:test:cli/score.e2e: the score command end to end, in-process.

Invented two-section fixture song with generic words under tests/fixtures/e2e/.
The real loader, phonology rules and scorer run; only the adapter factory is
patched to a stub SoundTool, except in the tool_missing case and the opt-in
renikud-marker run, which use the real adapter.
"""

import json
import os
import socket
from pathlib import Path

import pytest

import vocalign.cli
from vocalign.cli import main
from vocalign.phonology import PhonologyUnavailable, ToolName
from vocalign.phonology.renikud import MODEL_ENV

FIXTURES = Path(__file__).parent / "fixtures" / "e2e"
SONG = str(FIXTURES / "song.json")
DRAFT = str(FIXTURES / "draft.json")
EXPECTED = FIXTURES / "expected_report.json"
STRESS = chr(0x02C8)

# Hand-written phonemes per generic word; ' is the stress mark.
WORDS = {
    "בית": "b'ajit",
    "גדול": "gad'ol",
    "יום": "j'om",
    "טוב": "t'ov",
    "ים": "j'am",
    "חם": "x'am",
    "אור": "'or",
}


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
def stub_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(vocalign.cli, "make_sound_tool", lambda _name: StubTool())


def write_json(path: Path, data: object) -> str:
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return str(path)


# --- ydk:test:cli/score.e2e cases ---


@pytest.mark.usefixtures("stub_tool")
def test_happy_path_writes_the_expected_report_to_out(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "report.json"
    out.write_text("old content that must be overwritten", encoding="utf-8")

    assert main(["score", SONG, DRAFT, "--out", str(out)]) == 0

    assert out.read_bytes() == EXPECTED.read_bytes()
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.count("\n") == 1


@pytest.mark.usefixtures("stub_tool")
def test_happy_path_writes_the_expected_report_to_stdout(
    capsysbinary: pytest.CaptureFixture[bytes],
) -> None:
    assert main(["score", SONG, DRAFT]) == 0

    captured = capsysbinary.readouterr()
    assert captured.out == EXPECTED.read_bytes()


@pytest.mark.usefixtures("stub_tool")
def test_happy_path_prints_one_summary_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["score", SONG, DRAFT, "--out", str(tmp_path / "r.json")]) == 0

    report = json.loads(EXPECTED.read_text(encoding="utf-8"))
    counts = report["counts"]
    dropped = sum(group["dropped"] for group in report["rhyme_groups"])
    assert capsys.readouterr().err == (
        f"lines: {counts['pass']} pass, {counts['fail']} fail, "
        f"{counts['unreadable']} unreadable, "
        f"{counts['accepted_locked']} accepted_locked; "
        f"rhyme groups dropped: {dropped}; "
        f"soft penalty total: {report['soft_penalty_total']}\n"
    )


def test_expected_report_is_a_mixed_result() -> None:
    """Guard the golden file: it must exercise pass, fail, a locked line, a drop."""
    report = json.loads(EXPECTED.read_text(encoding="utf-8"))
    assert report["counts"]["pass"] >= 1
    assert report["counts"]["fail"] >= 1
    assert any(group["dropped"] for group in report["rhyme_groups"])
    assert [line["line_id"] for line in report["lines"]] == [
        "v-l1",
        "v-l2",
        "v-l3",
        "c-l1",
    ]
    assert report["lines"][3]["hebrew"] == "אור"


@pytest.mark.usefixtures("stub_tool")
def test_invalid_song(capsys: pytest.CaptureFixture[str]) -> None:
    song = str(FIXTURES / "invalid_song.json")

    assert main(["score", song, DRAFT]) == 2

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("error: SONG_MODEL_INVALID")
    pointers = [line for line in captured.err.splitlines() if line.startswith("  /")]
    assert len(pointers) == 2


@pytest.mark.usefixtures("stub_tool")
def test_unknown_preset(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["score", SONG, DRAFT, "--preset", "nope"]) == 2

    err = capsys.readouterr().err
    assert err.startswith("error: PRESET_INVALID")
    assert "song-feel" in err


def test_tool_missing(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv(MODEL_ENV, raising=False)

    assert main(["score", SONG, DRAFT]) == 3

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("error: PHONOLOGY_UNAVAILABLE")
    assert "Setup:" in captured.err


@pytest.mark.usefixtures("stub_tool")
def test_offline(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def refuse(*args: object, **kwargs: object) -> None:
        raise OSError("network use is not allowed")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    out = tmp_path / "report.json"

    assert main(["score", SONG, DRAFT, "--out", str(out)]) == 0
    assert out.read_bytes() == EXPECTED.read_bytes()


# --- the rest of the step1-overview.md errors table ---


@pytest.mark.usefixtures("stub_tool")
@pytest.mark.parametrize("which", ["song", "draft"])
def test_missing_input_file(
    which: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = str(tmp_path / "missing.json")
    argv = ["score", missing, DRAFT] if which == "song" else ["score", SONG, missing]

    assert main(argv) == 2

    assert capsys.readouterr().err.startswith("error: INPUT_FILE_UNREADABLE")


@pytest.mark.usefixtures("stub_tool")
def test_song_not_utf8(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    song = tmp_path / "song.json"
    song.write_bytes(b"\xff\xfe\x00not utf-8")

    assert main(["score", str(song), DRAFT]) == 2

    err = capsys.readouterr().err
    assert err.startswith("error: INPUT_FILE_UNREADABLE")
    assert "not UTF-8" in err


@pytest.mark.usefixtures("stub_tool")
def test_invalid_draft(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    draft = write_json(
        tmp_path / "draft.json",
        {"format_version": 1, "lines": {"nope": "יום", "c-l1": "אור"}},
    )

    assert main(["score", SONG, draft]) == 2

    err = capsys.readouterr().err
    assert err.startswith("error: DRAFT_INVALID")
    assert "/lines/nope" in err
    assert "/lines/c-l1" in err


@pytest.mark.usefixtures("stub_tool")
@pytest.mark.parametrize("text", ["day יום", "יום" + "\n" + "ים", " "])
def test_draft_text_problems(
    text: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    draft = write_json(
        tmp_path / "draft.json", {"format_version": 1, "lines": {"v-l3": text}}
    )

    assert main(["score", SONG, draft]) == 2

    err = capsys.readouterr().err
    assert err.startswith("error: DRAFT_INVALID")
    assert "/lines/v-l3" in err


def test_tool_crash_exits_3(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    class CrashingTool(StubTool):
        def phonemize_line(self, text: str) -> str:
            """Fail the way a crashing model does."""
            raise PhonologyUnavailable("renikud", "runtime error", "Reinstall.")

    monkeypatch.setattr(vocalign.cli, "make_sound_tool", lambda _name: CrashingTool())

    assert main(["score", SONG, DRAFT]) == 3

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("error: PHONOLOGY_UNAVAILABLE")


@pytest.mark.usefixtures("stub_tool")
def test_out_folder_missing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "no-such-folder" / "report.json"

    assert main(["score", SONG, DRAFT, "--out", str(out)]) == 2

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("error: OUTPUT_FILE_UNWRITABLE")
    assert not out.exists()


@pytest.mark.usefixtures("stub_tool")
def test_draft_with_no_lines_scores_only_locked_lines(
    tmp_path: Path, capsysbinary: pytest.CaptureFixture[bytes]
) -> None:
    draft = write_json(tmp_path / "draft.json", {"format_version": 1, "lines": {}})

    assert main(["score", SONG, draft]) == 0

    report = json.loads(capsysbinary.readouterr().out.decode("utf-8"))
    assert [line["line_id"] for line in report["lines"]] == ["c-l1"]


@pytest.mark.usefixtures("stub_tool")
def test_no_draft_lines_and_no_locked_lines_gives_zero_lines(
    tmp_path: Path, capsysbinary: pytest.CaptureFixture[bytes]
) -> None:
    song = str(Path(__file__).parent / "fixtures" / "song" / "minimal.json")
    draft = write_json(tmp_path / "draft.json", {"format_version": 1, "lines": {}})

    assert main(["score", song, draft]) == 0

    report = json.loads(capsysbinary.readouterr().out.decode("utf-8"))
    assert report["lines"] == []


@pytest.mark.usefixtures("stub_tool")
def test_unreadable_word_is_not_an_error(
    tmp_path: Path, capsysbinary: pytest.CaptureFixture[bytes]
) -> None:
    draft = write_json(
        tmp_path / "draft.json", {"format_version": 1, "lines": {"v-l3": "ים קר"}}
    )

    assert main(["score", SONG, draft]) == 0

    report = json.loads(capsysbinary.readouterr().out.decode("utf-8"))
    assert report["counts"]["unreadable"] == 1
    line = next(line for line in report["lines"] if line["line_id"] == "v-l3")
    assert [w["code"] for w in line["warnings"]] == ["unreadable_word"]


def test_internal_error_exits_1(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def boom(_name: str) -> StubTool:
        raise RuntimeError("boom")

    monkeypatch.setattr(vocalign.cli, "make_sound_tool", boom)

    assert main(["score", SONG, DRAFT]) == 1
    assert capsys.readouterr().err == "error: INTERNAL: boom\n"

    assert main(["score", SONG, DRAFT, "--debug"]) == 1
    assert "Traceback" in capsys.readouterr().err


# --- opt-in run with the real sound tool ---

_model = os.environ.get(MODEL_ENV, "")


@pytest.mark.renikud
@pytest.mark.skipif(
    not (_model and Path(_model).is_file()),
    reason=f"ReNikud model not installed: set {MODEL_ENV} to model.onnx",
)
def test_happy_path_with_the_real_tool(tmp_path: Path) -> None:
    """Real tool output may differ from the stub, so only the shape is compared."""
    out = tmp_path / "report.json"

    assert main(["score", SONG, DRAFT, "--out", str(out)]) == 0

    report = json.loads(out.read_text(encoding="utf-8"))
    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))
    assert report["tool"] == "renikud"
    assert [line["line_id"] for line in report["lines"]] == [
        line["line_id"] for line in expected["lines"]
    ]
