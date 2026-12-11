"""The vocalign command line (ydk:crosscut:cli/conventions)."""

import argparse
import sys

from vocalign.errors import EXIT_INVALID_INPUT, EXIT_OK, report_error, write_text
from vocalign.phonology import Phonology, make_sound_tool
from vocalign.phonology.accuracy import (
    Measure,
    load_test_set,
    mean,
    p95,
    run_lines,
)
from vocalign.scorer import ScoreReport, load_preset, report_json, score_draft
from vocalign.scorer.preset import DEFAULT_PRESET
from vocalign.song.store import load_draft, load_song

BUILT_TOOLS = ["renikud"]  # phonikud joins once its adapter is built


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser with its subcommands."""
    parser = argparse.ArgumentParser(
        prog="vocalign", description="Check Hebrew lyric lines against a song's melody."
    )
    parser.add_argument(
        "--debug", action="store_true", help="print the traceback of internal errors"
    )
    # Also accept --debug after the subcommand; SUPPRESS keeps a --debug given
    # before the subcommand from being reset to False.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--debug",
        action="store_true",
        default=argparse.SUPPRESS,
        help="print the traceback of internal errors",
    )
    commands = parser.add_subparsers(dest="command")
    score = commands.add_parser(
        "score",
        parents=[common],
        help="score a Hebrew draft against a song model",
    )
    score.add_argument("song", metavar="SONG", help="song model JSON")
    score.add_argument("draft", metavar="DRAFT", help="draft JSON")
    score.add_argument("--preset", default=DEFAULT_PRESET, help="preset id")
    score.add_argument("--out", help="write the report JSON here instead of stdout")
    test = commands.add_parser(
        "phonology-test",
        parents=[common],
        help="run the hand-checked phonology accuracy test",
    )
    test.add_argument("test_set", metavar="TEST_SET", help="test set JSON")
    test.add_argument(
        "--tool", choices=BUILT_TOOLS, default="renikud", help="sound tool to test"
    )
    test.add_argument("--out", help="write the report JSON here instead of stdout")
    return parser


def _summary(name: str, measure: Measure) -> str:
    verdict = "PASS" if measure.passed else "FAIL"
    return f"{name}: {measure.right}/{measure.total} {measure.percent:.2f}% {verdict}\n"


def _score(args: argparse.Namespace) -> int:
    """ydk:cli:vocalign/score: load, score, write the report, print one summary."""
    song = load_song(args.song)
    draft = load_draft(args.draft, song)
    preset = load_preset(args.preset)
    report = score_draft(song, draft, preset, Phonology(make_sound_tool("renikud")))
    text = report_json(report)
    if args.out is None:
        # Bytes, so the report is UTF-8 with LF line ends on every platform.
        buffer = getattr(sys.stdout, "buffer", None)
        if buffer is None:
            sys.stdout.write(text)
        else:
            sys.stdout.flush()
            buffer.write(text.encode("utf-8"))
            buffer.flush()
    else:
        write_text(args.out, text)
    sys.stderr.write(_score_summary(report))
    return EXIT_OK


def _score_summary(report: ScoreReport) -> str:
    counts = report.counts
    dropped = sum(group.dropped for group in report.rhyme_groups)
    return (
        f"lines: {counts['pass']} pass, {counts['fail']} fail, "
        f"{counts['unreadable']} unreadable, "
        f"{counts['accepted_locked']} accepted_locked; "
        f"rhyme groups dropped: {dropped}; "
        f"soft penalty total: {report.soft_penalty_total}\n"
    )


def _phonology_test(args: argparse.Namespace) -> int:
    """ydk:cli:vocalign/phonology-test: check the set before loading the tool."""
    lines = load_test_set(args.test_set)
    report, seconds = run_lines(lines, Phonology(make_sound_tool(args.tool)))
    text = report.model_dump_json(indent=2) + "\n"
    if args.out is None:
        sys.stdout.write(text)
    else:
        write_text(args.out, text)
    sys.stderr.write(
        _summary("syllables", report.syllables)
        + _summary("stress", report.stress)
        + _summary("optional sets", report.optional_sets)
        + f"seconds per line: mean {mean(seconds):.3f}, P95 {p95(seconds):.3f}\n"
    )
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    """Run the command line and return the exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "score":
            return _score(args)
        if args.command == "phonology-test":
            return _phonology_test(args)
        parser.print_usage(sys.stderr)
        return EXIT_INVALID_INPUT
    except Exception as exc:
        return report_error(exc, debug=args.debug, stderr=sys.stderr)
