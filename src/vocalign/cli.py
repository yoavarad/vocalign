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
    commands.add_parser(
        "score",
        parents=[common],
        help="score a Hebrew draft against a song model (not yet available)",
    )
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
        if args.command == "phonology-test":
            return _phonology_test(args)
        # score is not wired yet.
        parser.print_usage(sys.stderr)
        return EXIT_INVALID_INPUT
    except Exception as exc:
        return report_error(exc, debug=args.debug, stderr=sys.stderr)
