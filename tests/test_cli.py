import pytest

from vocalign.cli import build_parser, main


@pytest.mark.parametrize(
    ("argv", "debug"),
    [
        (["score"], False),
        (["--debug", "score"], True),
        (["score", "--debug"], True),
        (["phonology-test", "--debug"], True),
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


@pytest.mark.parametrize("command", ["score", "phonology-test"])
def test_unwired_subcommands_print_usage_and_exit_2(
    command: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main([command]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "usage:" in captured.err


def test_no_subcommand_prints_usage_and_exits_2(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main([]) == 2
    assert "usage:" in capsys.readouterr().err
