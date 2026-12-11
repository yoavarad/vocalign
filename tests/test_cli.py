import pytest

from vocalign.cli import build_parser, main


@pytest.mark.parametrize(
    ("argv", "debug"),
    [
        (["score"], False),
        (["--debug", "score"], True),
        (["score", "--debug"], True),
        (["phonology-test", "set.json", "--debug"], True),
    ],
)
def test_debug_is_accepted_before_and_after_the_subcommand(
    argv: list[str], debug: bool
) -> None:
    assert build_parser().parse_args(argv).debug is debug


def test_help_exits_0(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as info:
        main(["--help"])
    assert info.value.code == 0
    out = capsys.readouterr().out
    assert "score" in out
    assert "phonology-test" in out
    assert "--debug" in out


def test_unwired_score_prints_usage_and_exits_2(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["score"]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "usage:" in captured.err


def test_phonology_test_needs_a_test_set() -> None:
    with pytest.raises(SystemExit) as info:
        main(["phonology-test"])
    assert info.value.code == 2


def test_no_subcommand_prints_usage_and_exits_2(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main([]) == 2
    assert "usage:" in capsys.readouterr().err
