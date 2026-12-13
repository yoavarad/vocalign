"""The vocalign command line (ydk:crosscut:cli/conventions)."""

import argparse
import contextlib
import hashlib
import json
import os
import re
import sys
import time
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

from vocalign.errors import (
    EXIT_INVALID_INPUT,
    EXIT_OK,
    OutputDirNotEmpty,
    report_error,
    write_text,
)
from vocalign.models import LocalModel, ModelSettings
from vocalign.models.llama_cpp_adapter import LlamaCppModel
from vocalign.phonology import Phonology, make_sound_tool
from vocalign.phonology.accuracy import (
    Measure,
    load_test_set,
    mean,
    p95,
    run_lines,
)
from vocalign.ratings import write_template
from vocalign.scorer import ScoreReport, load_preset, report_json, score_draft
from vocalign.scorer.preset import DEFAULT_PRESET
from vocalign.softscore import SoftScorer
from vocalign.song import Draft
from vocalign.song.store import load_draft, load_song
from vocalign.translate import (
    RunLog,
    SectionLog,
    check_sections,
    run_pass_share,
    run_section,
)
from vocalign.translator import (
    Effort,
    Local5a,
    Translator,
    UnknownTranslator,
    get_translator,
    registered_names,
)

BUILT_TOOLS = ["renikud"]  # phonikud joins once its adapter is built

# Built-in translators, built on the loaded language model; registered ones are
# ready made. Both are known before a model loads, so an unknown
# --translator fails first.
TRANSLATORS: dict[str, Callable[[LocalModel], Translator]] = {"local-5a": Local5a}

# The pinned story models (ydk:lib:softscore/nli-model, embedding-model).
STORY_MODELS = {
    "nli_model": "cross-encoder/nli-deberta-v3-xsmall",
    "nli_revision": "a150876415327c80daeff35ca6f68f5ed8cf5c24",
    "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
    "embedding_revision": "1110a243fdf4706b3f48f1d95db1a4f5529b4d41",
}

_RATER = re.compile(r"^[A-Za-z0-9_-]{0,20}$")


def load_language_model() -> LocalModel:
    """Adapter factory: the resident model from the environment (ModelUnavailable)."""
    return LlamaCppModel.load(ModelSettings.from_env(os.environ))


def load_soft_scorer(model: LocalModel) -> SoftScorer:
    """Adapter factory: the soft scorer with the story models (exit 4 on failure)."""
    return SoftScorer.load(model, ModelSettings.from_env(os.environ))


def _drafts(text: str) -> int:
    if not text.isdigit() or not 1 <= int(text) <= 400:
        raise argparse.ArgumentTypeError("must be a whole number from 1 to 400")
    return int(text)


def _seed(text: str) -> int:
    if not text.isdigit():
        raise argparse.ArgumentTypeError("must be a whole number, 0 or more")
    return int(text)


def _rater(text: str) -> str:
    if not _RATER.fullmatch(text):
        raise argparse.ArgumentTypeError(
            "must be up to 20 letters, digits, _ or -, never a full name"
        )
    return text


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
    translate = commands.add_parser(
        "translate",
        parents=[common],
        help="translate song sections into Hebrew drafts, scored and picked",
    )
    translate.add_argument("song", metavar="SONG", help="song model JSON")
    translate.add_argument(
        "--section", action="append", required=True, help="section id (repeatable)"
    )
    translate.add_argument(
        "--out-dir", required=True, help="new or empty folder for the four outputs"
    )
    translate.add_argument(
        "--drafts", type=_drafts, default=40, help="drafts per section, 1-400"
    )
    translate.add_argument("--seed", type=_seed, default=0, help="base seed")
    translate.add_argument("--preset", default=DEFAULT_PRESET, help="preset id")
    translate.add_argument(
        "--translator", default="local-5a", help="registered translator name"
    )
    translate.add_argument(
        "--rater", type=_rater, default="", help="nickname for the ratings template"
    )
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


def _translate(args: argparse.Namespace) -> int:
    """ydk:cli:vocalign/translate: check, load, run each section, then write all."""
    start = time.perf_counter()
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    names = sorted({*TRANSLATORS, *registered_names()})
    if args.translator not in names:
        raise UnknownTranslator(args.translator, names)
    out = Path(args.out_dir)
    created = _claim_out_dir(out)
    written: list[Path] = []
    try:
        song = load_song(args.song)
        song_sha256 = hashlib.sha256(Path(args.song).read_bytes()).hexdigest()
        preset = load_preset(args.preset)
        check_sections(song, args.section)
        model = load_language_model()
        soft = load_soft_scorer(model)
        phonology = Phonology(make_sound_tool("renikud"))
        # A registered translator wins over the built-in of the same name.
        translator = (
            get_translator(args.translator)
            if args.translator in registered_names()
            else TRANSLATORS[args.translator](model)
        )
        effort = Effort(drafts=args.drafts, seed=args.seed)
        logs = [
            run_section(
                song,
                section.id,
                translator,
                soft,
                phonology,
                preset,
                effort,
                progress=_progress(section.id),
            )
            for section in song.sections
            if section.id in args.section
        ]
        draft = Draft(
            format_version=1,
            lines={
                outcome.line_id: outcome.picked.hebrew
                for log in logs
                for outcome in log.lines
                if outcome.picked is not None
            },
        )
        report = score_draft(song, draft, preset, phonology, soft)
        run_log = RunLog(
            run_id=run_id,
            vocalign_version=version("vocalign"),
            song_sha256=song_sha256,
            translator=args.translator,
            model={**model.describe(), **STORY_MODELS},
            preset=preset,
            effort=effort,
            sections=tuple(logs),
            pass_share=run_pass_share(logs),
            seconds=round(time.perf_counter() - start, 3),
        )
        draft_text = json.dumps(
            {"format_version": 1, "lines": dict(draft.lines)},
            ensure_ascii=False,
            indent=2,
        )
        _check_empty(out)  # never overwrite a file that appeared during the run
        for name, text in (
            ("draft.json", draft_text + "\n"),
            ("report.json", report_json(report)),
            ("run-log.json", run_log.model_dump_json(indent=2) + "\n"),
        ):
            written.append(out / name)
            write_text(out / name, text)
        written.append(out / "ratings.json")
        write_template(
            song,
            draft,
            run_id,
            args.rater,
            out / "ratings.json",
            flagged=[o.line_id for log in logs for o in log.lines if o.flagged],
        )
    except BaseException:
        for path in written:
            path.unlink(missing_ok=True)
        if created:
            with contextlib.suppress(OSError):
                out.rmdir()
        raise
    sys.stderr.write(_translate_summary(logs))
    return EXIT_OK


def _progress(section_id: str) -> Callable[[str], None]:
    """One stderr line per section phase as it starts."""

    def show(phase: str) -> None:
        sys.stderr.write(f"{section_id}: {phase}\n")

    return show


def _claim_out_dir(out: Path) -> bool:
    """Create --out-dir, or accept an existing empty one; True when created here."""
    try:
        out.mkdir()
        return True
    except FileExistsError:
        pass
    except FileNotFoundError:
        raise OutputDirNotEmpty(out, "parent folder missing") from None
    except PermissionError:
        raise OutputDirNotEmpty(out, "permission denied") from None
    except OSError as exc:
        raise OutputDirNotEmpty(out, exc.strerror or type(exc).__name__) from None
    if not out.is_dir():
        raise OutputDirNotEmpty(out, "a file is in the way")
    _check_empty(out)
    return False


def _check_empty(out: Path) -> None:
    """Raise OutputDirNotEmpty if the folder holds anything or cannot be listed."""
    try:
        if any(out.iterdir()):
            raise OutputDirNotEmpty(out)
    except OSError as exc:
        raise OutputDirNotEmpty(out, exc.strerror or type(exc).__name__) from None


def _translate_summary(logs: Sequence[SectionLog]) -> str:
    lines: list[str] = []
    for log in logs:
        sid = log.section_id
        lines.append(
            f"{sid}: pass share {log.pass_share} "
            f"({log.passing_lines} of {log.candidate_lines} candidate lines)"
        )
        lines.append(
            f"{sid}: rescued {log.repair_rescued} of {log.repair_tried} lines tried"
        )
        lines += [
            f"{sid}: flagged {o.line_id}: {' '.join(o.flag_reasons)}"
            for o in log.lines
            if o.flagged
        ]
        story = log.story
        if story is not None and story.suspect != "none":
            back = " / ".join(story.back_translation.splitlines())
            lines.append(
                f"{sid}: story suspect ({story.suspect}); back-translation: {back}"
            )
    return "".join(f"{line}\n" for line in lines)


def main(argv: list[str] | None = None) -> int:
    """Run the command line and return the exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "score":
            return _score(args)
        if args.command == "phonology-test":
            return _phonology_test(args)
        if args.command == "translate":
            return _translate(args)
        parser.print_usage(sys.stderr)
        return EXIT_INVALID_INPUT
    except Exception as exc:
        return report_error(exc, debug=args.debug, stderr=sys.stderr)
