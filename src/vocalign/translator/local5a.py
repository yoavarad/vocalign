"""The local translator 5a: generate-and-filter on the resident model.

One draft is one generate call (ydk:req:translator/draft-output). Prompts and
sampling settings are proposed (docs/specs/translator.md); the instruction format
is the step 0 spike's.
"""

import re
from collections import Counter

from vocalign.models import LocalModel, Sampling
from vocalign.models.llama_cpp_adapter import instruct_prompt
from vocalign.song import Draft
from vocalign.translator.entities import (
    UNUSABLE_REASONS,
    DraftBatch,
    LineTarget,
    SectionRequest,
    TaggedDraft,
)

TOKENS_PER_LINE = 48
LOCKED_MARK = "שורה קבועה, אין לכתוב אותה"

VOICE_WORDS = {
    "male": "גבר",
    "female": "אישה",
    "plural": "רבים",
    "no_preference": "ללא העדפה",
}
REGISTER_WORDS = {
    "everyday": "יומיומית",
    "spoken": "מדוברת",
    "poetic": "פיוטית",
}

# Vowel and cantillation marks, as in vocalign.phonology.normalize.
_MARKS = re.compile("[\u0591-\u05bd\u05bf\u05c1\u05c2\u05c4\u05c5\u05c7]")
_HEBREW_LETTER = re.compile("[\u05d0-\u05ea]")
_LATIN_LETTER = re.compile("[A-Za-z\u00c0-\u024f]")
# Direction marks a model may put before a number or around a line.
_BIDI = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069]")
# A line number with the punctuation around it (markdown bold included), then the
# line's text. In repair output a bare leading number is part of the line.
_NUMBERED = re.compile(r"^[(\[*\"']*\s*(\d+)\s*[.):\]\-\u2013\u2014*\"']*\s*(.*)$")
_NUMBERED_REPAIR = re.compile(r"^[(\[*\"']*\s*\d+\s*[.):\]\-\u2013\u2014*\"']+\s*(.*)$")
MAX_TOKENS = 1024


def _sampling(lines: int, seed: int) -> Sampling:
    return Sampling(
        temperature=0.8,
        top_p=0.95,
        top_k=40,
        min_p=0.05,
        max_tokens=min(TOKENS_PER_LINE * lines, MAX_TOKENS),
        seed=seed,
    )


def _clean(text: str) -> str:
    """Remove vowel and direction marks and collapse spaces."""
    return " ".join(_BIDI.sub("", _MARKS.sub("", text)).split())


def _row(row: str) -> str:
    """A raw output row without direction marks or outer spaces."""
    return _BIDI.sub("", row).strip()


def _line_problem(text: str) -> str | None:
    """latin_letters or empty_line for one cleaned line, else None."""
    if _LATIN_LETTER.search(text):
        return "latin_letters"
    if not _HEBREW_LETTER.search(text):
        return "empty_line"
    return None


def _target_text(number: int, line: LineTarget) -> str:
    text = f"{number}. {line.english}"
    if line.locked_hebrew is not None:
        return f"{text}\n   {LOCKED_MARK}: {line.locked_hebrew}"
    details = [f"הברות: {line.syllables} ({line.syllables_min}-{line.syllables_max})"]
    if line.rhyme_group is not None:
        details.append(f"קבוצת חרוז: {line.rhyme_group}")
    if line.kept_text:
        kept = ", ".join(f'"{kept}"' for kept in line.kept_text)
        details.append(f"חייבת להכיל: {kept}")
    return f"{text}\n   " + ". ".join(details) + "."


def _voice_text(request: SectionRequest) -> str:
    return (
        f"מי ששר: {VOICE_WORDS[request.voice.singer]}. "
        f"פונה אל: {VOICE_WORDS[request.voice.addressee]}. "
        f"משלב: {REGISTER_WORDS[request.register]}."
    )


def _context_text(request: SectionRequest) -> str:
    if not request.context:
        return ""
    lines = "\n".join(request.context)
    return f"הקשר מהקטעים הסמוכים (באנגלית, לא לתרגם):\n{lines}\n\n"


def _expected(request: SectionRequest) -> list[tuple[int, str]]:
    """Prompt number and line id of every non-locked line."""
    return [
        (number, line.line_id)
        for number, line in enumerate(request.lines, start=1)
        if line.locked_hebrew is None
    ]


def draft_prompt(request: SectionRequest) -> str:
    """The Hebrew instruction for one whole-section draft (proposed)."""
    numbers = ", ".join(str(number) for number, _ in _expected(request))
    targets = "\n".join(
        _target_text(number, line) for number, line in enumerate(request.lines, start=1)
    )
    message = (
        "תרגם את קטע השיר הבא מאנגלית לעברית כך שאפשר יהיה לשיר אותו. "
        "לכל שורה מצוין מספר ההברות הרצוי והטווח המותר, אות קבוצת החרוז "
        "(שורות באותה קבוצה מתחרזות) ומילים שהשורה חייבת להכיל.\n"
        f"{_voice_text(request)}\n\n"
        f"{_context_text(request)}"
        f"שורות הקטע:\n{targets}\n\n"
        f"כתוב שורה אחת בעברית לכל אחת מהשורות {numbers}, "
        "ממוספרת כמו באנגלית, ותו לא: בלי הסברים ובלי השורות הקבועות."
    )
    return instruct_prompt(message)


def repair_prompt(request: SectionRequest) -> str:
    """The Hebrew instruction for rewriting the repair note's line only (proposed)."""
    note = request.repair
    if note is None:
        raise ValueError("repair_line needs a request with a repair note")
    number, line = next(
        (number, line)
        for number, line in enumerate(request.lines, start=1)
        if line.line_id == note.line_id
    )
    section = "\n".join(
        f"{n}. {other.english}" for n, other in enumerate(request.lines, start=1)
    )
    failing = "\n".join(
        f"- {candidate.hebrew} ({'; '.join(candidate.reasons)})"
        for candidate in note.failing
    )
    tried = f"ניסיונות קודמים שנכשלו, והסיבות:\n{failing}\n\n" if failing else ""
    message = (
        "תרגם מחדש שורה אחת בלבד משיר, מאנגלית לעברית, כך שאפשר יהיה לשיר אותה.\n"
        f"{_voice_text(request)}\n\n"
        f"{_context_text(request)}"
        f"שורות הקטע באנגלית:\n{section}\n\n"
        f"השורה לתרגום:\n{_target_text(number, line)}\n\n"
        f"{tried}"
        f"כתוב רק את שורה {number} בעברית, בלי מספור ובלי הסברים."
    )
    return instruct_prompt(message)


def parse_draft(
    text: str, cut_off: bool, expected: list[tuple[int, str]]
) -> dict[str, str] | str:
    """Lines by id, or the first reason the output is unusable (rules 2-3)."""
    rows = text.splitlines()
    last = expected[-1][0]
    start = next((i for i, row in enumerate(rows) if _number(row) == last), len(rows))
    end = next((i for i in range(start, len(rows)) if not rows[i].strip()), len(rows))
    numbered = [
        (int(found.group(1)), _clean(found.group(2)))
        for row in rows[:end]
        if (found := _NUMBERED.match(_row(row)))
    ]
    if [number for number, _ in numbered] != [number for number, _ in expected]:
        return "wrong_line_count"
    for reason in ("latin_letters", "empty_line"):
        if any(_line_problem(line) == reason for _, line in numbered):
            return reason
    if cut_off:
        return "cut_off"
    ids = dict(expected)
    return {ids[number]: line for number, line in numbered}


def parse_repair(text: str, cut_off: bool) -> str | None:
    """The first line when it is non-empty Hebrew without Latin letters (rule 5).

    A cut-off output whose first line never ended is unusable too.
    """
    rows = text.splitlines()
    if not rows or (cut_off and len(rows) == 1):
        return None
    first = _row(rows[0])
    found = _NUMBERED_REPAIR.match(first)
    line = _clean(found.group(1) if found else first)
    return None if _line_problem(line) else line


def _number(row: str) -> int | None:
    found = _NUMBERED.match(_row(row))
    return int(found.group(1)) if found else None


class Local5a:
    """ydk:contract:translator/Translator, registered as local-5a."""

    def __init__(self, model: LocalModel) -> None:
        """Write with the given resident model."""
        self._model = model

    @property
    def name(self) -> str:
        """Registry name."""
        return "local-5a"

    def write_drafts(
        self, request: SectionRequest, count: int, base_seed: int
    ) -> DraftBatch:
        """One generate call per draft; draft i uses base_seed + i."""
        expected = _expected(request)
        drafts: list[TaggedDraft] = []
        unusable = Counter(dict.fromkeys(UNUSABLE_REASONS, 0))
        if not expected:  # every line locked: nothing to write
            return DraftBatch(drafts=(), requested=count, unusable=unusable)
        prompt = draft_prompt(request)
        for i in range(count):
            seed = base_seed + i
            output = self._model.generate(prompt, _sampling(len(expected), seed))
            parsed = parse_draft(output, output.cut_off, expected)
            if isinstance(parsed, str):
                unusable[parsed] += 1
            else:
                draft = Draft(format_version=1, lines=parsed)
                drafts.append(TaggedDraft(index=i, seed=seed, draft=draft))
        return DraftBatch(drafts=tuple(drafts), requested=count, unusable=unusable)

    def repair_line(self, request: SectionRequest, seed: int) -> str | None:
        """One new line for the repair note's line, or None when unusable."""
        output = self._model.generate(repair_prompt(request), _sampling(1, seed))
        return parse_repair(output, output.cut_off)
