"""ScoreReport assembly, report- and line-level warnings and deterministic JSON
(ydk:contract:scorer/Scorer score_draft, ydk:entity:scorer/ScoreReport,
ydk:entity:scorer/Warning, ydk:req:scorer/kept-text,
ydk:req:phonology/unreadable-word, ydk:req:song/override-scope).

Invented two-section song; a stub phonology returns fixed word sounds per text.
"""

import ast
import itertools
import json
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

import vocalign.scorer
from vocalign.phonology import LineSounds, RhymeSound, Syllable, WordForm, WordSounds
from vocalign.scorer import (
    ScoreReport,
    load_preset,
    report_json,
    score_draft,
    score_line,
)
from vocalign.song import (
    Draft,
    Line,
    Note,
    PronunciationOverride,
    Section,
    Slot,
    Song,
)
from vocalign.song.model import KeptText, Lock, Voice

PRESET = load_preset()
LINE_CODES = {"unreadable_word", "kept_text_missing", "search_truncated"}
REPORT_CODES = {"override_unused", "dropped_rhyme", "rhyme_line_unreadable"}
_SOUNDS = itertools.cycle(c + v for c in "tkmnsrlpdgbvfzh" for v in "aiuoe")
LA = RhymeSound(tail="a", onset="l", previous_vowel="", open=True)
UT = RhymeSound(tail="ut", onset="", previous_vowel="", open=False)


def slot() -> Slot:
    return Slot(
        english_syllable="la",
        notes=(Note(pitch=60, onset=0.0, length=0.5),),
        strength="normal",
    )


THREE = (slot(), slot(), slot())


def form(count: int, dropped: int = 0) -> WordForm:
    return WordForm(
        syllables=[
            Syllable(phonemes=next(_SOUNDS), stressed=i == 0, prefix=False)
            for i in range(count)
        ],
        optional_dropped=dropped,
    )


def word(written: str, *forms: WordForm, ending: RhymeSound = LA) -> WordSounds:
    return WordSounds(
        written=written,
        normalized=written.strip(",."),
        readable=True,
        forms=list(forms),
        source="tool",
        rhyme_sound=ending,
    )


def unreadable(written: str) -> WordSounds:
    return WordSounds(
        written=written,
        normalized=written,
        readable=False,
        unreadable_reason="no_vowel",
        forms=[],
        source="tool",
    )


class StubPhonology:
    """Fixed words per text."""

    def __init__(self, lines: dict[str, list[WordSounds]]) -> None:
        self.lines = lines

    def analyze_line(
        self,
        text: str,
        overrides: Sequence[PronunciationOverride] = (),
        line_id: str | None = None,
    ) -> LineSounds:
        """Return the fixed words for `text`."""
        return LineSounds(
            text=text, tool="phonikud", tool_output="", words=self.lines[text]
        )


def make_line(
    line_id: str,
    rhyme: str | None = None,
    lock: Lock = "none",
    locked_hebrew: str | None = None,
    kept: tuple[KeptText, ...] = (),
) -> Line:
    return Line(
        id=line_id,
        english="la la la",
        rhyme_group=rhyme,
        slots=THREE,
        lock=lock,
        locked_hebrew=locked_hebrew,
        kept_text=kept,
    )


def make_song(
    *sections: tuple[str, Sequence[Line]],
    overrides: tuple[PronunciationOverride, ...] = (),
) -> Song:
    return Song(
        format_version=1,
        title="שיר בדוי",
        voice=Voice(singer="male", addressee="female"),
        sections=tuple(
            Section(id=sid, name=sid, lines=tuple(lines)) for sid, lines in sections
        ),
        pronunciation_overrides=overrides,
    )


# --- line-level warnings (score_line) ---------------------------------------


def test_missing_kept_text_gives_one_warning_and_keeps_status() -> None:
    kept = KeptText(english="la", hebrew="גד הו", first_slot=0, slot_count=2)
    song = make_song(("verse", [make_line("v1", kept=(kept,))]))
    words = [word("גד", form(1)), word("אב", form(1)), word("הו", form(1))]
    phon = StubPhonology({"גד אב הו": words})

    score = score_line(song, "v1", "גד אב הו", PRESET, phon)

    assert score.status == "pass"
    [warning] = score.warnings
    assert warning.code == "kept_text_missing"
    assert warning.line_id == "v1"
    assert "גד הו" in warning.message


def test_unreadable_word_warning_names_each_word_position() -> None:
    song = make_song(("verse", [make_line("v1")]))
    phon = StubPhonology(
        {"אב גד הו": [word("אב", form(1)), unreadable("גד"), unreadable("הו")]}
    )

    score = score_line(song, "v1", "אב גד הו", PRESET, phon)

    assert score.status == "unreadable"
    assert [w.code for w in score.warnings] == ["unreadable_word", "unreadable_word"]
    assert all(w.line_id == "v1" for w in score.warnings)
    first, second = score.warnings
    assert "word 2 ('גד')" in first.message
    assert "word 3 ('הו')" in second.message
    assert "pronunciation override" in first.message


def test_search_truncated_gives_warning() -> None:
    preset = PRESET.model_copy(update={"max_form_combinations": 1})
    song = make_song(("verse", [make_line("v1")]))
    phon = StubPhonology({"אב": [word("אב", form(3), form(2, dropped=1))]})

    score = score_line(song, "v1", "אב", preset, phon)

    assert [w.code for w in score.warnings] == ["search_truncated"]
    assert score.warnings[0].line_id == "v1"


# --- report ------------------------------------------------------------------


def two_section_song() -> Song:
    locked = make_line("c1", rhyme="A", lock="hand_written", locked_hebrew="הו הו")
    return make_song(
        (
            "verse",
            [make_line("v1", rhyme="A"), make_line("v2", rhyme="A"), make_line("v3")],
        ),
        ("chorus", [locked, make_line("c2", rhyme="A"), make_line("c3")]),
        overrides=(
            PronunciationOverride(word="אב", forms=("a'b",)),
            PronunciationOverride(word="זה", forms=("ze",)),
            PronunciationOverride(word="גד", line_id="c3", forms=("gad",)),
        ),
    )


def two_section_phonology() -> StubPhonology:
    return StubPhonology(
        {
            "אב": [word("אב", form(3))],
            "גד": [word("גד", form(3), ending=UT)],
            "הו הו": [word("הו", form(2)), word("הו", form(2))],
            "גד גד": [unreadable("גד"), word("גד", form(2))],
        }
    )


DRAFT = Draft(format_version=1, lines={"v1": "אב", "v2": "גד", "c2": "גד גד"})


def test_report_structure_counts_and_total() -> None:
    report = score_draft(two_section_song(), DRAFT, PRESET, two_section_phonology())

    assert isinstance(report, ScoreReport)
    assert report.format_version == 1
    assert report.song_title == "שיר בדוי"
    assert report.preset == "song-feel"
    assert report.tool == "phonikud"
    assert [line.line_id for line in report.lines] == ["v1", "v2", "c1", "c2"]
    assert report.counts == {
        "pass": 2,
        "fail": 0,
        "unreadable": 1,
        "accepted_locked": 1,
    }
    assert [(g.section_id, g.group, g.grade) for g in report.rhyme_groups] == [
        ("verse", "A", "none")
    ]
    expected = sum(line.soft_penalty for line in report.lines) + sum(
        g.penalty for g in report.rhyme_groups
    )
    assert report.soft_penalty_total == expected
    assert report.soft_penalty_total == PRESET.rhyme_penalty["none"]


def test_report_warnings_are_the_three_report_kinds() -> None:
    report = score_draft(two_section_song(), DRAFT, PRESET, two_section_phonology())

    assert [(w.code, w.line_id) for w in report.warnings] == [
        ("dropped_rhyme", None),
        ("rhyme_line_unreadable", "c2"),
        ("override_unused", None),
        ("override_unused", None),
    ]
    unused = [w.message for w in report.warnings if w.code == "override_unused"]
    assert "זה" in unused[0]
    assert "'גד' for line c3" in unused[1]
    assert {w.code for w in report.warnings} <= REPORT_CODES
    for line in report.lines:
        assert {w.code for w in line.warnings} <= LINE_CODES
    assert [w.code for w in report.lines[3].warnings] == ["unreadable_word"]


def test_override_used_on_any_scored_line_gives_no_warning() -> None:
    song = make_song(
        ("verse", [make_line("v1")]),
        overrides=(PronunciationOverride(word="אב", line_id="v1", forms=("a'b",)),),
    )
    phon = StubPhonology({"אב,": [word("אב,", form(3))]})
    draft = Draft(format_version=1, lines={"v1": "אב,"})

    report = score_draft(song, draft, PRESET, phon)

    assert report.warnings == ()


def test_empty_draft_without_locked_lines_is_an_empty_report() -> None:
    song = make_song(("verse", [make_line("v1")]))
    phon = StubPhonology({"": []})

    report = score_draft(song, Draft(format_version=1, lines={}), PRESET, phon)

    assert report.tool == "phonikud"
    assert report.lines == ()
    assert report.rhyme_groups == ()
    assert report.soft_penalty_total == 0.0
    assert report.counts == dict.fromkeys(
        ("pass", "fail", "unreadable", "accepted_locked"), 0
    )


# --- serialization -----------------------------------------------------------


def test_two_runs_serialize_to_identical_bytes() -> None:
    phon = two_section_phonology()
    first = report_json(score_draft(two_section_song(), DRAFT, PRESET, phon))
    second = report_json(score_draft(two_section_song(), DRAFT, PRESET, phon))

    assert first.encode("utf-8") == second.encode("utf-8")


def test_json_is_two_space_indented_hebrew_unescaped_stable_keys() -> None:
    text = report_json(
        score_draft(two_section_song(), DRAFT, PRESET, two_section_phonology())
    )

    assert text.endswith("}\n")
    assert '\n  "format_version": 1,' in text
    assert "שיר בדוי" in text
    assert "\\u05" not in text
    data = json.loads(text)
    assert list(data) == [
        "format_version",
        "song_title",
        "preset",
        "tool",
        "lines",
        "rhyme_groups",
        "soft_penalty_total",
        "counts",
        "warnings",
    ]
    assert list(data["counts"]) == ["pass", "fail", "unreadable", "accepted_locked"]
    assert "time" not in text.lower()


# --- architecture ------------------------------------------------------------

# Tool packages and their adapters (vocalign.phonology.renikud, a future phonikud).
_ADAPTERS = {"renikud", "phonikud", "onnxruntime"}


def _adapters(modules: set[str]) -> set[str]:
    return {m for m in modules if _ADAPTERS & set(m.split("."))}


def test_scorer_sources_import_no_tool_adapter() -> None:
    folder = Path(vocalign.scorer.__file__).parent
    imported: set[str] = set()
    for path in folder.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module)
    assert _adapters(imported) == set()


def test_importing_scorer_loads_no_tool_adapter() -> None:
    code = "import sys, vocalign.scorer; print(*sys.modules)"
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert _adapters(set(result.stdout.split())) == set()
