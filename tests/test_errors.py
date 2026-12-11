import io
from pathlib import Path

import pytest

from vocalign.errors import (
    EXIT_INTERNAL,
    EXIT_INVALID_INPUT,
    EXIT_OK,
    EXIT_TOOL_UNAVAILABLE,
    InputFileUnreadable,
    OutputFileUnwritable,
    VocalignError,
    read_text,
    report_error,
    write_text,
)


def test_exit_codes() -> None:
    assert (EXIT_OK, EXIT_INTERNAL, EXIT_INVALID_INPUT, EXIT_TOOL_UNAVAILABLE) == (
        0,
        1,
        2,
        3,
    )


def test_vocalign_error_renders_code_message_then_one_line_per_problem() -> None:
    err = VocalignError(
        "SOME_CODE",
        "the file has 2 problems",
        ["/a: first problem", "/b: second problem"],
        2,
    )
    assert err.render() == (
        "error: SOME_CODE: the file has 2 problems\n"
        "  /a: first problem\n"
        "  /b: second problem\n"
    )


def test_vocalign_error_without_problems_renders_one_line() -> None:
    err = VocalignError("SOME_CODE", "something is wrong", [], 2)
    assert err.render() == "error: SOME_CODE: something is wrong\n"


def test_input_file_unreadable_format_and_exit_code() -> None:
    err = InputFileUnreadable("song.json", "not found")
    assert err.code == "INPUT_FILE_UNREADABLE"
    assert err.exit_code == 2
    assert err.render() == (
        "error: INPUT_FILE_UNREADABLE: cannot read song.json: not found\n"
    )


def test_output_file_unwritable_format_and_exit_code() -> None:
    err = OutputFileUnwritable("out/report.json", "parent folder missing")
    assert err.code == "OUTPUT_FILE_UNWRITABLE"
    assert err.exit_code == 2
    assert err.render() == (
        "error: OUTPUT_FILE_UNWRITABLE: "
        "cannot write out/report.json: parent folder missing\n"
    )


def test_report_error_prints_vocalign_error_and_returns_its_exit_code() -> None:
    stderr = io.StringIO()
    code = report_error(
        InputFileUnreadable("song.json", "not UTF-8"), debug=False, stderr=stderr
    )
    assert code == 2
    assert stderr.getvalue() == (
        "error: INPUT_FILE_UNREADABLE: cannot read song.json: not UTF-8\n"
    )


def test_report_error_maps_unexpected_exception_to_exit_1_without_traceback() -> None:
    stderr = io.StringIO()
    code = report_error(RuntimeError("boom"), debug=False, stderr=stderr)
    assert code == 1
    assert stderr.getvalue() == "error: INTERNAL: boom\n"


def test_report_error_prints_traceback_only_with_debug() -> None:
    try:
        raise RuntimeError("boom")
    except RuntimeError as exc:
        stderr = io.StringIO()
        code = report_error(exc, debug=True, stderr=stderr)
    assert code == 1
    assert "Traceback" in stderr.getvalue()
    assert stderr.getvalue().endswith("error: INTERNAL: boom\n")


def test_report_error_names_the_exception_type_when_it_has_no_message() -> None:
    stderr = io.StringIO()
    code = report_error(RuntimeError(), debug=False, stderr=stderr)
    assert code == 1
    assert stderr.getvalue() == "error: INTERNAL: RuntimeError\n"


def test_str_of_vocalign_error_is_its_message() -> None:
    assert str(InputFileUnreadable("song.json", "not found")) == (
        "cannot read song.json: not found"
    )


def test_read_text_directory(tmp_path: Path) -> None:
    with pytest.raises(InputFileUnreadable) as info:
        read_text(tmp_path)
    assert info.value.reason


def test_write_text_to_a_directory(tmp_path: Path) -> None:
    with pytest.raises(OutputFileUnwritable) as info:
        write_text(tmp_path, "x")
    assert info.value.reason


def test_write_text_parent_is_a_file(tmp_path: Path) -> None:
    parent = tmp_path / "not-a-folder"
    parent.write_text("x", encoding="utf-8")
    with pytest.raises(OutputFileUnwritable) as info:
        write_text(parent / "report.json", "x")
    assert info.value.reason


def test_read_text_returns_utf8_content(tmp_path: Path) -> None:
    path = tmp_path / "lines.txt"
    path.write_bytes("שלום עולם\n".encode())
    assert read_text(path) == "שלום עולם\n"


def test_read_text_missing_file(tmp_path: Path) -> None:
    path = tmp_path / "missing.json"
    with pytest.raises(InputFileUnreadable) as info:
        read_text(path)
    assert info.value.message == f"cannot read {path}: not found"


def test_read_text_not_utf8(tmp_path: Path) -> None:
    path = tmp_path / "latin.txt"
    path.write_bytes(b"caf\xe9\n")
    with pytest.raises(InputFileUnreadable) as info:
        read_text(path)
    assert info.value.message == f"cannot read {path}: not UTF-8"


def test_write_text_writes_utf8_with_lf(tmp_path: Path) -> None:
    path = tmp_path / "report.json"
    write_text(path, "שלום\nworld\n")
    assert path.read_bytes() == "שלום\nworld\n".encode()


def test_write_text_overwrites_existing_file(tmp_path: Path) -> None:
    path = tmp_path / "report.json"
    path.write_text("old content", encoding="utf-8")
    write_text(path, "new")
    assert path.read_text(encoding="utf-8") == "new"


def test_write_text_missing_folder(tmp_path: Path) -> None:
    path = tmp_path / "no-such-folder" / "report.json"
    with pytest.raises(OutputFileUnwritable) as info:
        write_text(path, "x")
    assert info.value.message == f"cannot write {path}: parent folder missing"


def test_exit_code_4_is_model_unavailable() -> None:
    from vocalign.errors import EXIT_MODEL_UNAVAILABLE

    assert EXIT_MODEL_UNAVAILABLE == 4


def test_model_unavailable_format_and_exit_code() -> None:
    from vocalign.errors import ModelUnavailable

    err = ModelUnavailable("package missing", "run uv sync --group translator")
    assert err.code == "MODEL_UNAVAILABLE"
    assert err.exit_code == 4
    assert err.free_mib is None
    assert err.render() == (
        "error: MODEL_UNAVAILABLE: language model unavailable: package missing. "
        "run uv sync --group translator\n"
    )


def test_model_unavailable_carries_free_memory() -> None:
    from vocalign.errors import ModelUnavailable

    err = ModelUnavailable("out of GPU memory", "close other GPU programs", 812)
    assert err.free_mib == 812
    assert err.reason == "out of GPU memory"
    assert err.hint == "close other GPU programs"
