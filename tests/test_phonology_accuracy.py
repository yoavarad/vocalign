"""ydk:test:phonology/accuracy.unit: counting rules on invented fixtures, stub tool."""

import json
import re
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest

from vocalign import cli
from vocalign.cli import main
from vocalign.errors import InputFileUnreadable
from vocalign.phonology import (
    LineSounds,
    Phonology,
    PhonologyUnavailable,
    SoundTool,
    ToolName,
)
from vocalign.phonology.accuracy import (
    AccuracyReport,
    CheckedWord,
    FormCounts,
    HandCheckedLine,
    Measure,
    Miss,
    TestSetInvalid,
    count_measures,
    p95,
    parse_test_set,
    run,
    sign_test,
)
from vocalign.song import PronunciationOverride

STRESS = chr(0x02C8)
CHI = chr(0x03C7)
SH = chr(0x0283)
HEBREW = re.compile("[֐-׿]")

# Invented generic words: written form -> stub tool phonemes (ASCII: ' is stress).
PHONEMES = {
    "שלום": f"{SH}a'lom",
    "ילד": "'jeled",
    "בית": "'bajit",
    "שמש": f"'{SH}eme{SH}",
    "זמן": "ze'man",
    "רוח": f"'rua{CHI}",
}


def ipa(ascii_phonemes: str) -> str:
    """Write test phonemes and forms in ASCII: ' is the stress mark."""
    return ascii_phonemes.replace("'", STRESS)


class RecordingTool:
    """Stub SoundTool: records every call and answers with hand-written phonemes."""

    def __init__(self, answer: Callable[[str], str] | None = None) -> None:
        self.answer = answer or (
            lambda text: " ".join(PHONEMES[w] for w in text.split())
        )
        self.calls: list[str] = []

    def name(self) -> ToolName:
        """Tool id."""
        return "renikud"

    def phonemize_line(self, text: str) -> str:
        """Record the call and answer."""
        self.calls.append(text)
        return ipa(self.answer(text))


def words_tool(table: dict[str, str]) -> RecordingTool:
    return RecordingTool(lambda text: " ".join(table[w] for w in text.split()))


def line(line_id: str, words: Sequence[tuple[str, Sequence[str]]]) -> HandCheckedLine:
    return HandCheckedLine(
        id=line_id,
        category="everyday",
        text=" ".join(w for w, _ in words),
        words=tuple(
            CheckedWord(written=w, forms=tuple(ipa(f) for f in fs)) for w, fs in words
        ),
    )


def measure_lines(lines: Sequence[HandCheckedLine], tool: SoundTool) -> AccuracyReport:
    phonology = Phonology(tool)
    sounds = [phonology.analyze_line(hand.text) for hand in lines]
    return count_measures(lines, sounds, "renikud")


# --- measures ---


def test_measures_match_a_hand_count() -> None:
    lines = [
        line("l1", [("שלום", [f"{SH}a.'lom"]), ("ילד", ["'je.led"])]),
        line("l2", [("בית", ["'ba.jit"]), ("שמש", [f"'{SH}e.me{SH}"])]),
        line("l3", [("זמן", ["ze.'man"]), ("רוח", [f"'ru.a{CHI}", f"'rua{CHI}"])]),
    ]
    tool = words_tool(
        {
            "שלום": f"{SH}a'lom",
            "ילד": "'jalad",  # vowels differ: syllables miss (and a sound error)
            "בית": "ba'jit",  # stress wrong from the start and from the end
            "שמש": f"'{SH}eme{SH}",
            "זמן": "ze'man",  # the tool adds the dropped-shva form; user has one
            "רוח": f"'rua{CHI}",  # both forms, same as the user
        }
    )
    report = measure_lines(lines, tool)
    assert report.tool == "renikud"
    assert (report.lines, report.words) == (3, 6)
    assert report.syllables == Measure(right=5, total=6, percent=83.33, passed=False)
    assert report.stress == Measure(right=5, total=6, percent=83.33, passed=False)
    assert report.optional_sets == Measure(right=1, total=2, percent=50.0, passed=False)
    assert report.sound_errors == 1
    assert report.unreadable == 0
    assert report.misses == [
        Miss(line_id="l1", word=1, failed=["syllables", "sound"]),
        Miss(line_id="l2", word=0, failed=["stress"]),
        Miss(line_id="l3", word=0, failed=["optional_set"]),
    ]
    assert report.passed is False


def test_missing_and_extra_forms_are_counted_per_rule_without_a_bar() -> None:
    lines = [
        line("l1", [("זמן", ["ze.'man"]), ("רוח", [f"'ru.a{CHI}"])]),
        line(
            "l2",
            [("שלום", [f"{SH}a.'lom", f"'{SH}lom"]), ("ילד", ["'je.led", "je.'led"])],
        ),
        line("l3", [("בית", ["'ba.jit", "be.'ba.jit"]), ("שמש", [f"'{SH}e.me{SH}"])]),
    ]
    tool = words_tool(
        {
            "זמן": "ze'man",  # extra: the shva-drop form
            "רוח": f"'rua{CHI}",  # extra: the furtive-patah form
            "שלום": f"{SH}a'lom",  # missing: one syllable fewer
            "ילד": "'jeled",  # missing: same count, other stress
            "בית": "'bajit",  # missing: one syllable more
            "שמש": f"'{SH}eme{SH}",
        }
    )
    report = measure_lines(lines, tool)
    assert report.optional_sets.passed is False
    assert report.optional_form_counts == FormCounts(
        words_missing=3,
        missing_by_count={
            "fewer_syllables": 1,
            "same_syllables": 1,
            "more_syllables": 1,
        },
        words_extra=2,
        extra_by_rule={
            "spoken": 0,
            "furtive_patah": 1,
            "shva_drop": 1,
            "shva_restore": 0,
            "furtive_patah_shva_drop": 0,
            "furtive_patah_shva_restore": 0,
        },
    )


def test_restored_form_is_attributed_to_restore() -> None:
    lines = [line("l1", [("זמן", ["'zman"])])]
    report = measure_lines(lines, words_tool({"זמן": "zm'an"}))
    assert report.optional_form_counts.words_extra == 1
    assert report.optional_form_counts.extra_by_rule["shva_restore"] == 1
    assert report.optional_form_counts.words_missing == 0


def test_unreadable_word_adds_no_form_counts() -> None:
    lines = [line("l1", [("זמן", ["ze.'man", "'zman"])])]
    report = measure_lines(lines, words_tool({"זמן": "zeman"}))
    assert report.unreadable == 1
    assert report.optional_form_counts.words_missing == 0
    assert report.optional_form_counts.words_extra == 0


def test_all_right_passes_every_bar() -> None:
    lines = [line("l1", [("שלום", [f"{SH}a.'lom"]), ("זמן", ["ze.'man", "'zman"])])]
    report = measure_lines(lines, RecordingTool())
    assert report.syllables == Measure(right=2, total=2, percent=100.0, passed=True)
    assert report.stress.passed is True
    assert report.optional_sets == Measure(right=1, total=1, percent=100.0, passed=True)
    assert report.misses == []
    assert report.passed is True


def test_stress_from_end_is_not_charged_twice() -> None:
    lines = [line("l1", [("שלום", [f"{SH}a.'lom"])])]
    report = measure_lines(lines, words_tool({"שלום": f"{SH}ae'lom"}))
    assert report.syllables.right == 0
    assert report.stress.right == 1
    assert report.misses == [Miss(line_id="l1", word=0, failed=["syllables", "sound"])]


def test_optional_measure_counts_only_words_with_more_than_one_form() -> None:
    lines = [line("l1", [("שלום", [f"{SH}a.'lom"]), ("זמן", ["ze.'man"])])]
    report = measure_lines(lines, RecordingTool())
    assert report.optional_sets == Measure(right=0, total=1, percent=0.0, passed=False)
    assert report.misses == [Miss(line_id="l1", word=1, failed=["optional_set"])]


def test_unreadable_word_is_wrong_on_every_measure_but_no_sound_error() -> None:
    lines = [
        line("l1", [("שלום", [f"{SH}a.'lom"]), ("זמן", ["ze.'man", "'zman"])]),
        line("l2", [("בית", ["'ba.jit"]), ("ילד", ["'je.led"])]),
    ]

    def answer(text: str) -> str:
        if text.startswith("שלום"):
            return f"{SH}a'lom zeman"  # second word has no stress mark
        return "'bajit"  # one token for two words

    report = measure_lines(lines, RecordingTool(answer))
    assert report.unreadable == 3
    assert report.sound_errors == 0
    assert report.syllables.right == 1
    assert report.stress.right == 1
    assert report.optional_sets == Measure(right=0, total=1, percent=0.0, passed=False)
    assert report.misses == [
        Miss(
            line_id="l1",
            word=1,
            failed=["syllables", "stress", "optional_set", "unreadable"],
        ),
        Miss(line_id="l2", word=0, failed=["syllables", "stress", "unreadable"]),
        Miss(line_id="l2", word=1, failed=["syllables", "stress", "unreadable"]),
    ]


def test_sound_error_counted_without_failing_syllables() -> None:
    lines = [line("l1", [("שלום", [f"{SH}a.'lom"])])]
    report = measure_lines(lines, words_tool({"שלום": "sa'lom"}))
    assert report.syllables.right == 1
    assert report.stress.right == 1
    assert report.sound_errors == 1
    assert report.misses == [Miss(line_id="l1", word=0, failed=["sound"])]


def test_bar_is_an_exact_95_percent() -> None:
    lines = [line(f"l{i}", [("שלום", [f"{SH}a.'lom"])]) for i in range(20)]
    answers = iter([f"{SH}a'lom"] * 19 + ["sa'lam"])
    report = measure_lines(lines, RecordingTool(lambda _text: next(answers)))
    assert report.syllables == Measure(right=19, total=20, percent=95.0, passed=True)


# --- the test set file ---

CATEGORIES = {
    "slang": 5,
    "names": 5,
    "vocal_shva": 10,
    "hataf": 5,
    "furtive_patah": 5,
    "everyday": 20,
}
PLAIN = [
    ("שלום", [f"{SH}a.'lom"]),
    ("ילד", ["'je.led"]),
    ("בית", ["'ba.jit"]),
    ("שמש", [f"'{SH}e.me{SH}"]),
]
OPTIONAL = ("זמן", ["ze.'man", "'zman"])


def make_set(
    lines: int = 50,
    plain_words: int = 4,
    optional_lines: int = 30,
    categories: dict[str, int] | None = None,
) -> list[dict[str, Any]]:
    """A synthetic test set: plain words, plus one optional word on some lines."""
    order = [c for c, n in (categories or CATEGORIES).items() for _ in range(n)]
    entries: list[dict[str, Any]] = []
    for i in range(lines):
        words = ([OPTIONAL] if i < optional_lines else []) + [
            PLAIN[k % len(PLAIN)] for k in range(plain_words)
        ]
        entries.append(
            {
                "id": f"line-{i + 1:02d}",
                "category": order[i % len(order)],
                "text": " ".join(w for w, _ in words),
                "words": [
                    {"written": w, "forms": [ipa(f) for f in fs]} for w, fs in words
                ],
            }
        )
    return entries


def write_set(tmp_path: Path, data: object) -> Path:
    path = tmp_path / "set.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def problems_of(data: object) -> list[str]:
    with pytest.raises(TestSetInvalid) as info:
        parse_test_set(json.dumps(data, ensure_ascii=False), "set.json")
    error = info.value
    assert error.code == "TEST_SET_INVALID"
    assert error.exit_code == 2
    assert error.path == "set.json"
    assert (
        error.message == f"set.json: {len(error.problems)} problem(s) in the test set"
    )
    assert len(error.details) == len(error.problems)
    for problem in error.problems:
        assert not HEBREW.search(problem)
    return error.problems


def test_valid_set_parses() -> None:
    data = make_set(plain_words=5)
    lines = parse_test_set(json.dumps(data, ensure_ascii=False), "set.json")
    assert len(lines) == 50
    assert sum(len(hand.words) for hand in lines) == 280


def test_undersized_49_line_set_is_refused() -> None:
    problems = problems_of(make_set(lines=49, plain_words=5))
    assert problems == [": the test set has 49 lines; it needs exactly 50."]


def test_short_set_lists_every_shortfall() -> None:
    problems = problems_of(
        make_set(plain_words=3, optional_lines=10, categories={"everyday": 1})
    )
    assert any("160" in p and "250" in p for p in problems)
    assert any("10" in p and "30" in p for p in problems)
    for category in ("slang", "names", "vocal_shva", "hataf", "furtive_patah"):
        assert any(category in p for p in problems)
    assert not any("everyday" in p for p in problems)
    assert all(p.startswith(": ") for p in problems)
    assert len(problems) == 7


def test_malformed_set_lists_every_problem() -> None:
    data = make_set()
    data[0]["category"] = "poetry"
    data[1]["words"] = data[1]["words"][:-1]
    data[2]["words"][1]["written"] = "ים"
    data[3]["words"][0]["forms"] = ["ze.man"]
    data[4]["words"][0]["forms"] = [ipa("z'eman")]
    data[5]["words"][0]["forms"] = [ipa("ze.'man"), ipa("ze.'man")]
    data[6]["words"][0]["forms"] = [ipa("z.'man")]
    data[7]["id"] = "line-01"
    data[8]["id"] = "שורה"
    data[9]["words"][0]["forms"] = []
    pointers = [p.split(": ", 1)[0] for p in problems_of(data)]
    assert "/0/category" in pointers
    assert "/1/words" in pointers
    assert "/2/words/1/written" in pointers
    assert "/3/words/0/forms/0" in pointers
    assert "/4/words/0/forms/0" in pointers
    assert "/5/words/0/forms/1" in pointers
    assert "/6/words/0/forms/0" in pointers
    assert "/7/id" in pointers
    assert "/8/id" in pointers
    assert "/9/words/0/forms" in pointers


def test_unhashable_values_are_refused_not_crashed() -> None:
    data = make_set()
    data[0]["category"] = []
    data[1]["id"] = {}
    data[2]["words"][0]["forms"] = [[ipa("ze.'man")]]
    pointers = [p.split(": ", 1)[0] for p in problems_of(data)]
    assert "/0/category" in pointers
    assert "/1/id" in pointers
    assert any(p.startswith("/2/words/0/forms") for p in pointers)


def test_invalid_json_is_refused_without_echo() -> None:
    with pytest.raises(TestSetInvalid) as info:
        parse_test_set("[{שלום", "set.json")
    assert info.value.problems == [": Not valid JSON."]


def test_top_level_must_be_a_list() -> None:
    assert len(problems_of({"lines": []})) == 1


# --- run ---


def test_run_on_a_valid_set_returns_a_report(tmp_path: Path) -> None:
    tool = RecordingTool()
    result = run(write_set(tmp_path, make_set(plain_words=5)), Phonology(tool))
    report = result.report
    assert (report.lines, report.words) == (50, 280)
    assert report.optional_sets.total == 30
    assert report.passed is True
    assert len(result.line_seconds) == 50
    assert len(tool.calls) == 50
    assert not HEBREW.search(report.model_dump_json())


def test_run_refuses_an_undersized_set(tmp_path: Path) -> None:
    with pytest.raises(TestSetInvalid):
        run(write_set(tmp_path, make_set(lines=49)), Phonology(RecordingTool()))


class OverrideRecordingPhonology(Phonology):
    """Real Phonology that records the overrides it is given."""

    def __init__(self, tool: SoundTool) -> None:
        super().__init__(tool)
        self.overrides: list[Sequence[PronunciationOverride]] = []

    def analyze_line(
        self,
        text: str,
        overrides: Sequence[PronunciationOverride] = (),
        line_id: str | None = None,
    ) -> LineSounds:
        """Record the overrides, then analyse as usual."""
        self.overrides.append(overrides)
        return super().analyze_line(text, overrides, line_id)


def test_run_never_passes_overrides(tmp_path: Path) -> None:
    tool = RecordingTool()
    phonology = OverrideRecordingPhonology(tool)
    report = run(write_set(tmp_path, make_set(plain_words=5)), phonology).report
    assert len(phonology.overrides) == 50
    assert all(len(overrides) == 0 for overrides in phonology.overrides)
    assert len(tool.calls) == 50
    assert report.tool == "renikud"
    assert report.passed is True


def test_run_missing_file_is_unreadable(tmp_path: Path) -> None:
    with pytest.raises(InputFileUnreadable):
        run(tmp_path / "missing.json", Phonology(RecordingTool()))


def test_p95_nearest_rank() -> None:
    assert p95([float(i) for i in range(20, 0, -1)]) == 19.0
    assert p95([0.5]) == 0.5


# --- command line ---


@pytest.fixture
def stub_tool(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    calls: list[str] = []

    def make(name: ToolName) -> SoundTool:
        calls.append(name)
        return RecordingTool()

    monkeypatch.setattr(cli, "make_sound_tool", make)
    return calls


SUMMARY = re.compile(
    r"syllables: 280/280 100\.00% PASS\n"
    r"stress: 280/280 100\.00% PASS\n"
    r"optional sets: 30/30 100\.00% PASS\n"
    r"seconds per line: mean \d+\.\d{3}, P95 \d+\.\d{3}\n"
)


def test_cli_writes_report_to_stdout(
    tmp_path: Path, stub_tool: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    path = write_set(tmp_path, make_set(plain_words=5))
    assert main(["phonology-test", str(path)]) == 0
    captured = capsys.readouterr()
    report = AccuracyReport.model_validate_json(captured.out)
    assert report.passed is True
    assert captured.out == report.model_dump_json(indent=2) + "\n"
    assert SUMMARY.fullmatch(captured.err)
    assert not HEBREW.search(captured.out + captured.err)
    assert stub_tool == ["renikud"]


def test_cli_writes_report_to_out(
    tmp_path: Path, stub_tool: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "report.json"
    path = write_set(tmp_path, make_set(plain_words=5))
    argv = ["phonology-test", str(path), "--tool", "renikud", "--out", str(out)]
    assert main(argv) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert SUMMARY.fullmatch(captured.err)
    AccuracyReport.model_validate_json(out.read_text(encoding="utf-8"))


def test_cli_exit_0_when_bars_fail(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    table = {**PHONEMES, "ילד": "'jalad"}
    monkeypatch.setattr(cli, "make_sound_tool", lambda _name: words_tool(table))
    path = write_set(tmp_path, make_set(plain_words=5))
    assert main(["phonology-test", str(path)]) == 0
    captured = capsys.readouterr()
    assert "syllables: 230/280 82.14% FAIL\n" in captured.err
    assert not HEBREW.search(captured.out + captured.err)


def test_cli_invalid_set_exits_2_without_loading_the_tool(
    tmp_path: Path, stub_tool: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["phonology-test", str(write_set(tmp_path, make_set(lines=49)))]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("error: TEST_SET_INVALID: ")
    assert not HEBREW.search(captured.err)
    assert stub_tool == []


def test_cli_missing_file_exits_2(
    tmp_path: Path, stub_tool: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["phonology-test", str(tmp_path / "missing.json")]) == 2
    assert capsys.readouterr().err.startswith("error: INPUT_FILE_UNREADABLE: ")
    assert stub_tool == []


def test_cli_invalid_set_with_hebrew_name_hides_path(
    tmp_path: Path, stub_tool: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "שירים.json"
    data = json.dumps(make_set(lines=49), ensure_ascii=False)
    path.write_text(data, encoding="utf-8")
    assert main(["phonology-test", str(path)]) == 2
    err = capsys.readouterr().err
    assert "<test set file>" in err
    assert not HEBREW.search(err)


def test_cli_missing_file_with_hebrew_name_hides_path(
    tmp_path: Path, stub_tool: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["phonology-test", str(tmp_path / "חסר.json")]) == 2
    err = capsys.readouterr().err
    assert "<test set file>" in err
    assert not HEBREW.search(err)


def test_cli_invalid_set_with_plain_name_shows_path(
    tmp_path: Path, stub_tool: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    path = write_set(tmp_path, make_set(lines=49))
    assert main(["phonology-test", str(path)]) == 2
    assert str(path) in capsys.readouterr().err


def test_cli_unwritable_out_exits_2(
    tmp_path: Path, stub_tool: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    path = write_set(tmp_path, make_set(plain_words=5))
    out = tmp_path / "no-folder" / "report.json"
    assert main(["phonology-test", str(path), "--out", str(out)]) == 2
    assert capsys.readouterr().err.startswith("error: OUTPUT_FILE_UNWRITABLE: ")


def test_cli_unbuilt_tool_is_a_bad_argument(tmp_path: Path) -> None:
    with pytest.raises(SystemExit) as info:
        main(["phonology-test", str(tmp_path / "set.json"), "--tool", "phonikud"])
    assert info.value.code == 2


def test_cli_tool_unavailable_exits_3(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def unavailable(name: ToolName) -> SoundTool:
        raise PhonologyUnavailable(name, "model file missing", "Install it.")

    monkeypatch.setattr(cli, "make_sound_tool", unavailable)
    path = write_set(tmp_path, make_set(plain_words=5))
    assert main(["phonology-test", str(path)]) == 3
    assert capsys.readouterr().err.startswith("error: PHONOLOGY_UNAVAILABLE: ")


def test_cli_unexpected_error_exits_1(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def crash(_text: str) -> str:
        raise RuntimeError("boom")

    monkeypatch.setattr(cli, "make_sound_tool", lambda _name: RecordingTool(crash))
    path = write_set(tmp_path, make_set(plain_words=5))
    assert main(["phonology-test", str(path)]) == 1
    assert capsys.readouterr().err == "error: INTERNAL: boom\n"


# --- sign test ---


def report_with_misses(*misses: Miss) -> AccuracyReport:
    measure = Measure(right=0, total=10, percent=0.0, passed=False)
    return AccuracyReport(
        tool="renikud",
        lines=1,
        words=10,
        syllables=measure,
        stress=measure,
        optional_sets=measure,
        sound_errors=0,
        unreadable=0,
        optional_form_counts=FormCounts(
            words_missing=0, missing_by_count={}, words_extra=0, extra_by_rule={}
        ),
        misses=list(misses),
        passed=False,
    )


def wrong(*positions: int) -> list[Miss]:
    return [Miss(line_id="l1", word=p, failed=["stress"]) for p in positions]


def test_sign_test_all_one_way() -> None:
    a = report_with_misses(*wrong(0, 1, 2, 3, 4, 5))
    b = report_with_misses(Miss(line_id="l1", word=7, failed=["sound"]))
    result = sign_test(a, b)
    assert (result.a_better, result.b_better) == (0, 6)
    assert result.p_value == pytest.approx(0.03125)
    assert result.too_small is False


def test_sign_test_mixed_split() -> None:
    a = report_with_misses(*wrong(0, 1, 2, 3, 4, 9))
    b = report_with_misses(*wrong(5, 9))
    result = sign_test(a, b)
    assert (result.a_better, result.b_better) == (1, 5)
    assert result.p_value == pytest.approx(14 / 64)


def test_sign_test_too_small() -> None:
    result = sign_test(report_with_misses(*wrong(0, 1, 2, 3, 4)), report_with_misses())
    assert result.too_small is True
    assert result.p_value is None
    assert sign_test(report_with_misses(), report_with_misses()).too_small is True


def test_sign_test_needs_the_same_set() -> None:
    other = report_with_misses().model_copy(update={"words": 11})
    with pytest.raises(ValueError, match="same test set"):
        sign_test(report_with_misses(), other)
