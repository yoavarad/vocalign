"""The 50-line accuracy test (ydk:contract:phonology/AccuracyTest).

Implements ydk:req:phonology/hand-check-protocol: check the test set, analyse
every line without overrides, count three measures. Reports hold counts and
word positions, never Hebrew text.
"""

import json
import math
import re
import time
from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from pathlib import Path
from statistics import fmean
from typing import Annotated, Literal, NamedTuple, get_args

import pydantic
from pydantic import BaseModel, ConfigDict, Field, StrictStr

from vocalign.errors import (
    EXIT_INVALID_INPUT,
    InputFileUnreadable,
    VocalignError,
    read_text,
)
from vocalign.phonology.analysis import Phonology
from vocalign.phonology.entities import LineSounds, ToolName, WordForm, WordSounds
from vocalign.phonology.forms import FormRule, labelled_forms
from vocalign.phonology.normalize import normalize_line, strip_punctuation
from vocalign.phonology.syllables import STRESS, VOWELS
from vocalign.song.validity import Problem, _pointer, _structure_problems

BAR = 95
MIN_LINES = 50
MIN_WORDS = 250
MIN_OPTIONAL_WORDS = 30
MIN_CATEGORIES = {
    "everyday": 10,
    "slang": 5,
    "names": 5,
    "vocal_shva": 10,
    "hataf": 5,
    "furtive_patah": 5,
}
SIGNIFICANCE = Fraction(5, 100)
_HEBREW_LETTER = re.compile("[א-ת]")
_HEBREW_BLOCK = re.compile("[\\u0590-\\u05ff]")
HIDDEN_PATH = "<test set file>"

Category = Literal["everyday", "slang", "names", "vocal_shva", "hataf", "furtive_patah"]
Failure = Literal["syllables", "stress", "optional_set", "sound", "unreadable"]
MissingKind = Literal["fewer_syllables", "same_syllables", "more_syllables"]
WRONG: frozenset[Failure] = frozenset(
    ("syllables", "stress", "optional_set", "unreadable")
)


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class CheckedWord(_Model):
    """One word of a hand-checked line: 1-4 forms in override notation, spoken first."""

    written: Annotated[StrictStr, Field(min_length=1)]
    forms: tuple[StrictStr, ...] = Field(min_length=1, max_length=4)


class HandCheckedLine(_Model):
    """ydk:entity:phonology/HandCheckedLine"""

    id: Annotated[StrictStr, Field(min_length=1)]
    category: Category
    text: StrictStr
    words: tuple[CheckedWord, ...] = Field(min_length=1)


class Measure(_Model):
    """Right out of total, percent and whether the 95% bar passes."""

    right: int
    total: int
    percent: float
    passed: bool


class Miss(_Model):
    """One word with any failure: line id, 0-based word position, what failed."""

    line_id: str
    word: int
    failed: list[Failure]


class FormCounts(_Model):
    """Parts of the optional-set misses (ADR 0010): counts only, no bar.

    Words whose key lists a form the tool lacks, split by that form's syllable
    count against the tool's spoken form, and words with a tool form the key
    does not list, split by the rule that made it. A word counts once per kind.
    """

    words_missing: int
    missing_by_count: dict[MissingKind, int]
    words_extra: int
    extra_by_rule: dict[FormRule, int]


class AccuracyReport(_Model):
    """ydk:entity:phonology/AccuracyReport: no Hebrew text and no timing."""

    tool: ToolName
    lines: int
    words: int
    syllables: Measure
    stress: Measure
    optional_sets: Measure
    sound_errors: int
    unreadable: int
    optional_form_counts: FormCounts
    misses: list[Miss]
    passed: bool


class TestSetInvalid(VocalignError):
    """ydk:exception:phonology/TestSetInvalid"""

    __test__ = False  # not a pytest test class

    def __init__(self, path: str, details: list[Problem]) -> None:
        super().__init__(
            "TEST_SET_INVALID",
            f"{path}: {len(details)} problem(s) in the test set",
            [f"{p.pointer}: {p.message}" for p in details],
            EXIT_INVALID_INPUT,
        )
        self.path = path
        self.details = details


class AccuracyRun(NamedTuple):
    """The report, and the seconds each line's analysis took (kept out of it)."""

    report: AccuracyReport
    line_seconds: list[float]


class SignTest(NamedTuple):
    """Exact two-sided sign test on the words where two tools differ."""

    a_better: int
    b_better: int
    p_value: float | None
    too_small: bool


# --- the test set ---


def parse_test_set(text: str, path: str) -> list[HandCheckedLine]:
    """Parse and check a test set; raise TestSetInvalid listing every problem.

    No problem message echoes the file's text.
    """
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        raise TestSetInvalid(path, [Problem("", "Not valid JSON.")]) from None
    if not isinstance(data, list):
        raise TestSetInvalid(
            path, [Problem("", "the test set must be a JSON list of lines.")]
        )
    lines: list[HandCheckedLine] = []
    problems: list[Problem] = []
    for i, entry in enumerate(data):
        try:
            lines.append(HandCheckedLine.model_validate(entry))
        except pydantic.ValidationError as exc:
            problems.extend(
                Problem(_pointer(i) + p.pointer, p.message)
                for p in _structure_problems(exc)
            )
    entries = [(i, e) for i, e in enumerate(data) if isinstance(e, dict)]
    problems.extend(_id_problems(entries))
    for i, entry in entries:
        problems.extend(_word_problems(i, entry))
    problems.extend(_size_problems(data))
    problems = list(dict.fromkeys(problems))
    if problems:
        raise TestSetInvalid(path, problems)
    return lines


def _id_problems(entries: list[tuple[int, dict[str, object]]]) -> list[Problem]:
    problems = []
    seen: dict[str, int] = {}
    for i, entry in entries:
        line_id = entry.get("id")
        if not isinstance(line_id, str):
            continue
        if _HEBREW_LETTER.search(line_id):
            problems.append(
                Problem(
                    _pointer(i, "id"),
                    "id goes into the report, so it must have no Hebrew letters.",
                )
            )
        if line_id in seen:
            problems.append(
                Problem(_pointer(i, "id"), f"id is already used by /{seen[line_id]}.")
            )
        else:
            seen[line_id] = i
    return problems


def _word_problems(i: int, entry: dict[str, object]) -> list[Problem]:
    words = entry.get("words")
    if not isinstance(words, list):
        return []
    problems = []
    text = entry.get("text")
    if isinstance(text, str):
        tokens = normalize_line(text).split()
        if len(words) != len(tokens):
            problems.append(
                Problem(
                    _pointer(i, "words"),
                    f"has {len(words)} word entries but the text has "
                    f"{len(tokens)} words.",
                )
            )
        else:
            for j, (word, token) in enumerate(zip(words, tokens, strict=True)):
                written = word.get("written") if isinstance(word, dict) else None
                if isinstance(written, str) and strip_punctuation(
                    written
                ) != strip_punctuation(token):
                    problems.append(
                        Problem(
                            _pointer(i, "words", j, "written"),
                            f"does not match word {j + 1} of the text.",
                        )
                    )
    for j, word in enumerate(words):
        forms = word.get("forms") if isinstance(word, dict) else None
        if not isinstance(forms, list):
            continue
        for f, form in enumerate(forms):
            if not isinstance(form, str):
                continue
            message = (
                "form is listed more than once."
                if form in forms[:f]
                else _form_problem(form)
            )
            if message is not None:
                problems.append(Problem(_pointer(i, "words", j, "forms", f), message))
    return problems


def _form_problem(form: str) -> str | None:
    if form.count(STRESS) != 1:
        return f"form needs exactly one stress mark '{STRESS}'."
    for syllable in form.split("."):
        if STRESS in syllable[1:]:
            return f"form must put '{STRESS}' at the start of a syllable."
        if not any(vowel in syllable for vowel in VOWELS):
            return "form has a syllable without a vowel."
    return None


def _size_problems(data: list[object]) -> list[Problem]:
    entries = [e for e in data if isinstance(e, dict)]
    word_lists = [e["words"] for e in entries if isinstance(e.get("words"), list)]
    words = sum(len(w) for w in word_lists)
    optional = sum(
        isinstance(word, dict)
        and isinstance(word.get("forms"), list)
        and len(word["forms"]) > 1
        for w in word_lists
        for word in w
    )
    categories = Counter(c for e in entries if isinstance(c := e.get("category"), str))
    messages = []
    if len(data) != MIN_LINES:
        messages.append(
            f"the test set has {len(data)} lines; it needs exactly {MIN_LINES}."
        )
    if words < MIN_WORDS:
        messages.append(
            f"the test set has {words} words; it needs at least {MIN_WORDS}."
        )
    if optional < MIN_OPTIONAL_WORDS:
        messages.append(
            f"the test set has {optional} words with more than one form; "
            f"it needs at least {MIN_OPTIONAL_WORDS}."
        )
    for category, needed in MIN_CATEGORIES.items():
        if categories[category] < needed:
            messages.append(
                f"category {category} has {categories[category]} lines; "
                f"it needs at least {needed}."
            )
    return [Problem("", message) for message in messages]


def shown_path(path: str | Path) -> str:
    """The path for error messages, or HIDDEN_PATH if it has Hebrew characters."""
    return HIDDEN_PATH if _HEBREW_BLOCK.search(str(path)) else str(path)


def load_test_set(path: str | Path) -> list[HandCheckedLine]:
    """Read and check a test set file (InputFileUnreadable, TestSetInvalid).

    Errors show the path only when it has no Hebrew characters.
    """
    shown = shown_path(path)
    try:
        text = read_text(path)
    except InputFileUnreadable as exc:
        raise InputFileUnreadable(shown, exc.reason) from None
    return parse_test_set(text, shown)


# --- counting ---

Key = tuple[tuple[str, ...], int]


class _Form(NamedTuple):
    phonemes: tuple[str, ...]
    stressed: int


def _user_form(form: str) -> _Form:
    syllables = form.split(".")
    return _Form(
        tuple(s.replace(STRESS, "") for s in syllables),
        next(k for k, s in enumerate(syllables) if STRESS in s),
    )


def _tool_form(form: WordForm) -> _Form:
    return _Form(
        tuple(s.phonemes for s in form.syllables),
        next(k for k, s in enumerate(form.syllables) if s.stressed),
    )


def _vowels(form: _Form) -> tuple[str, ...]:
    return tuple("".join(c for c in s if c in VOWELS) for s in form.phonemes)


def _key(form: _Form) -> Key:
    return _vowels(form), form.stressed


def _failures(word: tuple[str, ...], sounds: WordSounds) -> list[Failure]:
    user = [_user_form(f) for f in word]
    in_population = len(user) > 1 or len(sounds.forms) > 1
    if not sounds.readable:
        optional: list[Failure] = ["optional_set"] if in_population else []
        return ["syllables", "stress", *optional, "unreadable"]
    tool = [_tool_form(f) for f in sounds.forms]
    spoken, said = tool[0], user[0]
    failed: list[Failure] = []
    if _vowels(spoken) != _vowels(said):
        failed.append("syllables")
    n_tool, n_user = len(spoken.phonemes), len(said.phonemes)
    if not (
        spoken.stressed == said.stressed
        or n_tool - spoken.stressed == n_user - said.stressed
    ):
        failed.append("stress")
    if in_population and {_key(f) for f in tool} != {_key(f) for f in user}:
        failed.append("optional_set")
    if "".join(spoken.phonemes) != "".join(said.phonemes):
        failed.append("sound")
    return failed


def _form_kinds(
    word: tuple[str, ...], sounds: WordSounds
) -> tuple[set[MissingKind], set[FormRule]]:
    """Kinds of missing and extra forms of one readable word."""
    user = {_key(form): form for form in map(_user_form, word)}
    rules = labelled_forms(sounds.forms[0], sounds.normalized, sounds.written)
    tool = {
        _key(_tool_form(form)): rule
        for (rule, _), form in zip(rules, sounds.forms, strict=True)
    }
    spoken = len(sounds.forms[0].syllables)
    missing: set[MissingKind] = {
        "fewer_syllables"
        if len(form.phonemes) < spoken
        else "more_syllables"
        if len(form.phonemes) > spoken
        else "same_syllables"
        for key, form in user.items()
        if key not in tool
    }
    return missing, {rule for key, rule in tool.items() if key not in user}


def _measure(right: int, total: int) -> Measure:
    return Measure(
        right=right,
        total=total,
        percent=round(100 * right / total, 2) if total else 0.0,
        passed=total > 0 and right * 100 >= BAR * total,
    )


def count_measures(
    lines: Sequence[HandCheckedLine], sounds: Sequence[LineSounds], tool: ToolName
) -> AccuracyReport:
    """Count the three measures; sounds[i].words[j] answers lines[i].words[j].

    No size check here: that belongs to parse_test_set.
    """
    misses: list[Miss] = []
    words = optional_total = 0
    wrong: Counter[str] = Counter()
    missing: Counter[MissingKind] = Counter()
    extra: Counter[FormRule] = Counter()
    words_missing = words_extra = 0
    for hand, line_sounds in zip(lines, sounds, strict=True):
        for j, (word, word_sounds) in enumerate(
            zip(hand.words, line_sounds.words, strict=True)
        ):
            words += 1
            in_population = len(word.forms) > 1 or len(word_sounds.forms) > 1
            optional_total += in_population
            if in_population and word_sounds.readable:
                lacks, adds = _form_kinds(word.forms, word_sounds)
                missing.update(lacks)
                extra.update(adds)
                words_missing += bool(lacks)
                words_extra += bool(adds)
            failed = _failures(word.forms, word_sounds)
            wrong.update(failed)
            if failed:
                misses.append(Miss(line_id=hand.id, word=j, failed=failed))
    syllables = _measure(words - wrong["syllables"], words)
    stress = _measure(words - wrong["stress"], words)
    optional_sets = _measure(optional_total - wrong["optional_set"], optional_total)
    return AccuracyReport(
        tool=tool,
        lines=len(lines),
        words=words,
        syllables=syllables,
        stress=stress,
        optional_sets=optional_sets,
        sound_errors=wrong["sound"],
        unreadable=wrong["unreadable"],
        optional_form_counts=FormCounts(
            words_missing=words_missing,
            missing_by_count={kind: missing[kind] for kind in get_args(MissingKind)},
            words_extra=words_extra,
            extra_by_rule={rule: extra[rule] for rule in get_args(FormRule)},
        ),
        misses=misses,
        passed=syllables.passed and stress.passed and optional_sets.passed,
    )


# --- running ---


def run_lines(lines: Sequence[HandCheckedLine], phonology: Phonology) -> AccuracyRun:
    """Analyse each checked line without overrides, timing each, and count.

    lines must be non-empty (a checked test set always is).
    """
    sounds: list[LineSounds] = []
    seconds: list[float] = []
    for hand in lines:
        start = time.perf_counter()
        sounds.append(phonology.analyze_line(hand.text))
        seconds.append(time.perf_counter() - start)
    return AccuracyRun(count_measures(lines, sounds, sounds[0].tool), seconds)


def run(test_set_path: str | Path, phonology: Phonology) -> AccuracyRun:
    """Check the test set, then analyse and count (contract AccuracyTest)."""
    return run_lines(load_test_set(test_set_path), phonology)


def p95(seconds: Sequence[float]) -> float:
    """Nearest-rank 95th percentile; 0.0 for no values."""
    if not seconds:
        return 0.0
    rank = -(-95 * len(seconds) // 100)
    return sorted(seconds)[rank - 1]


def mean(seconds: Sequence[float]) -> float:
    """Mean; 0.0 for no values."""
    return fmean(seconds) if seconds else 0.0


# --- comparing two tools ---


def _wrong_words(report: AccuracyReport) -> set[tuple[str, int]]:
    return {
        (miss.line_id, miss.word)
        for miss in report.misses
        if WRONG.intersection(miss.failed)
    }


def sign_test(a: AccuracyReport, b: AccuracyReport) -> SignTest:
    """Exact two-sided sign test on words wrong in one report only.

    too_small when even the most lopsided split could not reach p < 0.05.
    """
    if (a.lines, a.words) != (b.lines, b.words):
        raise ValueError("the two reports must come from the same test set")
    wrong_a, wrong_b = _wrong_words(a), _wrong_words(b)
    a_better, b_better = len(wrong_b - wrong_a), len(wrong_a - wrong_b)
    n = a_better + b_better
    if n == 0 or Fraction(2, 2**n) >= SIGNIFICANCE:
        return SignTest(a_better, b_better, None, too_small=True)
    tail = sum(math.comb(n, i) for i in range(min(a_better, b_better) + 1))
    p = min(Fraction(1), Fraction(2 * tail, 2**n))
    return SignTest(a_better, b_better, float(p), too_small=False)
