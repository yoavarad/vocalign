"""Optional soft scorer in the scorer (ydk:req:softscore/report-fill; soft-scores.unit
cases report_layout and story_share).

Invented song; stub phonology and stub soft scorer with fixed outputs.
"""

import ast
import itertools
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import vocalign.scorer
from vocalign.phonology import LineSounds, RhymeSound, Syllable, WordForm, WordSounds
from vocalign.scorer import Preset, load_preset, score_draft, score_line
from vocalign.scorer.report import report_json
from vocalign.song import (
    Draft,
    Line,
    Note,
    PronunciationOverride,
    Section,
    Slot,
    Song,
)
from vocalign.song.model import Lock, Voice

PRESET = load_preset()
SOFT_KEYS = ["bends", "stress", "story", "naturalness", "mood", "voice", "register"]
_SOUNDS = itertools.cycle(c + v for c in "tkmnsrlpdgbvfzh" for v in "aiuoe")
LA = RhymeSound(tail="a", onset="l", previous_vowel="", open=True)


def slot() -> Slot:
    return Slot(
        english_syllable="la",
        notes=(Note(pitch=60, onset=0.0, length=0.5),),
        strength="normal",
    )


def word(written: str, count: int = 3) -> WordSounds:
    form = WordForm(
        syllables=[
            Syllable(phonemes=next(_SOUNDS), stressed=i == 0, prefix=False)
            for i in range(count)
        ],
        optional_dropped=0,
    )
    return WordSounds(
        written=written,
        normalized=written,
        readable=True,
        forms=[form],
        source="tool",
        rhyme_sound=LA,
    )


class StubPhonology:
    """One readable word per text."""

    def analyze_line(
        self,
        text: str,
        overrides: Sequence[PronunciationOverride] = (),
        line_id: str | None = None,
    ) -> LineSounds:
        """Analyse one line."""
        return LineSounds(
            text=text, tool="phonikud", tool_output="", words=[word(text)]
        )


@dataclass
class Penalty:
    """A result with a penalty."""

    penalty: float


class StubSoft:
    """Fixed naturalness penalty per line; fixed story penalty per call."""

    def __init__(self, natural: float = 0.25, story: float = 2.0) -> None:
        self.natural = natural
        self.story_penalty = story
        self.story_calls: list[tuple[list[str], list[str]]] = []

    def naturalness(self, hebrew: str, preset: Preset) -> Penalty:
        """Fixed penalty."""
        return Penalty(self.natural)

    def story(
        self, english_lines: list[str], hebrew_lines: list[str], preset: Preset
    ) -> Penalty:
        """Record the call; fixed penalty."""
        self.story_calls.append((english_lines, hebrew_lines))
        return Penalty(self.story_penalty)


def make_line(
    line_id: str,
    english: str = "la la la",
    lock: Lock = "none",
    locked_hebrew: str | None = None,
) -> Line:
    return Line(
        id=line_id,
        english=english,
        slots=(slot(), slot(), slot()),
        lock=lock,
        locked_hebrew=locked_hebrew,
    )


def make_song() -> Song:
    return Song(
        format_version=1,
        title="Invented song",
        voice=Voice(singer="male", addressee="female"),
        sections=(
            Section(
                id="verse",
                name="verse",
                lines=tuple(make_line(f"v{i}", f"verse {i}") for i in range(1, 5)),
            ),
            Section(
                id="chorus",
                name="chorus",
                lines=(
                    make_line("c1", "chorus one"),
                    make_line(
                        "c2",
                        "chorus two",
                        lock="hand_written",
                        locked_hebrew="kl",
                    ),
                    make_line("c3", "chorus three"),
                ),
            ),
            Section(id="bridge", name="bridge", lines=(make_line("b1", "bridge"),)),
        ),
    )


DRAFT = Draft(
    format_version=1,
    lines={"v1": "ab", "v2": "cd", "v3": "ef", "v4": "gh", "c1": "ij"},
)
# v1 v2 v3 v4 in verse; c1 + locked c2 in chorus; c3 and bridge have no Hebrew.


def test_without_soft_scorer_soft_values_are_step_1() -> None:
    report = score_draft(make_song(), DRAFT, PRESET, StubPhonology())
    for line in report.lines:
        assert list(line.soft) == SOFT_KEYS
        assert all(line.soft[k] == "not_scored" for k in SOFT_KEYS[2:])


def test_report_layout_same_keys_with_and_without_soft_scorer() -> None:
    import json

    plain = json.loads(
        report_json(score_draft(make_song(), DRAFT, PRESET, StubPhonology()))
    )
    soft = json.loads(
        report_json(
            score_draft(make_song(), DRAFT, PRESET, StubPhonology(), StubSoft())
        )
    )

    def shape(value: object) -> object:
        if isinstance(value, dict):
            return {k: shape(v) for k, v in value.items()}
        if isinstance(value, list):
            return [shape(v) for v in value[:1]]
        return None

    assert shape(plain) == shape(soft)
    assert [list(x["soft"]) for x in soft["lines"]] == [SOFT_KEYS] * len(soft["lines"])


def test_score_line_fills_naturalness_only() -> None:
    score = score_line(
        make_song(), "v1", "ab", PRESET, StubPhonology(), StubSoft(natural=0.12345)
    )
    assert score.soft["naturalness"] == 0.1235
    assert score.soft["story"] == "not_scored"
    assert all(score.soft[k] == "not_scored" for k in ("mood", "voice", "register"))
    assert score.soft_penalty == 0.1235
    assert score.rank_key[3] == 0.1235


def test_story_share_splits_section_penalty_across_reported_lines() -> None:
    soft = StubSoft(natural=0.0, story=2.0)
    report = score_draft(make_song(), DRAFT, PRESET, StubPhonology(), soft)
    verse = [x for x in report.lines if x.section_id == "verse"]
    assert [x.soft["story"] for x in verse] == [0.5] * 4
    assert sum(x.soft_penalty for x in verse) == 2.0
    assert report.soft_penalty_total == 4.0  # 2.0 per section, each counted once


def test_story_called_once_per_section_with_draft_lines_in_song_order() -> None:
    soft = StubSoft()
    report = score_draft(make_song(), DRAFT, PRESET, StubPhonology(), soft)
    assert soft.story_calls == [
        (["verse 1", "verse 2", "verse 3", "verse 4"], ["ab", "cd", "ef", "gh"]),
        (["chorus one", "chorus two"], ["ij", "kl"]),
    ]
    by_id = {x.line_id: x for x in report.lines}
    assert by_id["c1"].soft["story"] == by_id["c2"].soft["story"] == 1.0
    assert all(x.soft["naturalness"] == 0.25 for x in report.lines)


def test_section_without_draft_line_keeps_story_not_scored() -> None:
    # Only the locked line of the chorus is reported: no draft line, no story.
    draft = Draft(format_version=1, lines={"v1": "ab"})
    soft = StubSoft()
    report = score_draft(make_song(), draft, PRESET, StubPhonology(), soft)
    locked = next(x for x in report.lines if x.line_id == "c2")
    assert locked.soft["story"] == "not_scored"
    assert locked.soft["naturalness"] == 0.25
    assert len(soft.story_calls) == 1


def test_soft_penalty_total_includes_new_values_and_rounds() -> None:
    soft = StubSoft(natural=0.0, story=1.0)  # 1/3 per line of 3
    song = make_song()
    draft = Draft(format_version=1, lines={"v1": "ab", "v2": "cd", "v3": "ef"})
    report = score_draft(song, draft, PRESET, StubPhonology(), soft)
    assert [x.soft["story"] for x in report.lines[:3]] == [0.3333] * 3


def test_scorer_imports_no_model_or_translator_module() -> None:
    banned = (
        "vocalign.models",
        "vocalign.softscore",
        "vocalign.translator",
        "vocalign.picker",
        "vocalign.translate",
    )
    folder = Path(vocalign.scorer.__file__).parent
    imported: set[str] = set()
    for path in folder.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module)
    assert not {m for m in imported if m.startswith(banned)}
