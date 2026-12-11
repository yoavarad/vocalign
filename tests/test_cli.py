import pytest

from vocalign.cli import build_parser, main


@pytest.mark.parametrize(
    ("argv", "debug"),
    [
        (["score", "s.json", "d.json"], False),
        (["--debug", "score", "s.json", "d.json"], True),
        (["score", "s.json", "d.json", "--debug"], True),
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


def test_score_needs_a_song_and_a_draft() -> None:
    with pytest.raises(SystemExit) as info:
        main(["score", "s.json"])
    assert info.value.code == 2


def test_score_options_default_to_song_feel_and_stdout() -> None:
    args = build_parser().parse_args(["score", "s.json", "d.json"])
    assert (args.song, args.draft, args.preset, args.out) == (
        "s.json",
        "d.json",
        "song-feel",
        None,
    )


def test_phonology_test_needs_a_test_set() -> None:
    with pytest.raises(SystemExit) as info:
        main(["phonology-test"])
    assert info.value.code == 2


def test_no_subcommand_prints_usage_and_exits_2(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main([]) == 2
    assert "usage:" in capsys.readouterr().err
