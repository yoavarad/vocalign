"""The vocalign command line (ydk:crosscut:cli/conventions)."""

import argparse
import sys

from vocalign.errors import EXIT_INVALID_INPUT, report_error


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
    commands.add_parser(
        "phonology-test",
        parents=[common],
        help="run the hand-checked phonology accuracy test (not yet available)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the command line and return the exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        # score and phonology-test are not wired yet.
        parser.print_usage(sys.stderr)
        return EXIT_INVALID_INPUT
    except Exception as exc:
        return report_error(exc, debug=args.debug, stderr=sys.stderr)
