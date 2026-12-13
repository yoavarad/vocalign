"""SectionPipeline (ydk:test:translator/pipeline.unit) and the import rule.

Invented song; a test translator returning fixed drafts, a stub phonology (one form
per word, one syllable per letter) and a stub soft scorer. The real scorer and
picker are used, never mocked.
"""

import ast
import itertools
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import pytest

import vocalign
from vocalign.errors import EXIT_INVALID_INPUT
from vocalign.phonology import LineSounds, RhymeSound, Syllable, WordForm, WordSounds
from vocalign.scorer import Preset, load_preset
from vocalign.softscore.story import StoryCheck
from vocalign.song import (
    Draft,
    KeptText,
    Line,
    Note,
    PronunciationOverride,
    Section,
    Slot,
    Song,
    Voice,
)
from vocalign.song.model import BendKind, Lock, Strength
from vocalign.translate import (
    RunLog,
    SectionInvalid,
    SectionLog,
    build_request,
    check_sections,
    run_pass_share,
    run_section,
)
from vocalign.translator import (
    DraftBatch,
    Effort,
    RepairNote,
    SectionRequest,
    TaggedDraft,
    draft_seed,
    repair_seed,
)

PRESET = load_preset()
LA = RhymeSound(tail="a", onset="l", previous_vowel="", open=True)
_SOUNDS = itertools.cycle(c + v for c in "tkmnsrlpdgbvfzh" for v in "aiuoe")


# --- stubs ------------------------------------------------------------------


def _word(written: str) -> WordSounds:
    form = WordForm(
        syllables=[
            Syllable(phonemes=next(_SOUNDS), stressed=i == 0, prefix=False)
            for i in range(len(written))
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
    """One form per word with one syllable per letter."""

    def analyze_line(
        self,
        text: str,
        overrides: Sequence[PronunciationOverride] = (),
        line_id: str | None = None,
    ) -> LineSounds:
        """Analyse one line."""
        return LineSounds(
            text=text,
            tool="phonikud",
            tool_output="",
            words=[_word(w) for w in text.split()],
        )


def _checked(hebrew: Sequence[str]) -> StoryCheck:
    """A story check tagged with the Hebrew it was asked about."""
    return StoryCheck(
        back_translation=" / ".join(hebrew),
        contradiction=0.0,
        similarity=1.0,
        suspect="none",
        penalty=1.0,
    )


class StubSoft:
    """No naturalness penalty; a fixed story penalty; records story calls."""

    def __init__(self) -> None:
        """Start with no calls."""
        self.story_calls: list[tuple[list[str], list[str]]] = []

    @dataclass(frozen=True)
    class _Natural:
        penalty: float

    def naturalness(self, hebrew: str, preset: Preset) -> "StubSoft._Natural":
        """No penalty."""
        return StubSoft._Natural(0.0)

    def story(
        self, english_lines: list[str], hebrew_lines: list[str], preset: Preset
    ) -> StoryCheck:
        """Record the call."""
        self.story_calls.append((list(english_lines), list(hebrew_lines)))
        return _checked(hebrew_lines)


class TestTranslator:
    """Returns fixed drafts and records its calls."""

    __test__ = False

    def __init__(
        self,
        drafts: Sequence[dict[str, str]],
        unusable: dict[str, int] | None = None,
        repairs: dict[str, Sequence[str | None]] | None = None,
    ) -> None:
        """Store the drafts to return and each line's scripted repair attempts."""
        self.drafts = drafts
        self.unusable = unusable or {}
        self.calls: list[tuple[SectionRequest, int, int]] = []
        self.repairs = repairs or {}
        self.repair_calls: list[tuple[SectionRequest, int]] = []

    @property
    def name(self) -> str:
        """Registry name."""
        return "test"

    def write_drafts(
        self, request: SectionRequest, count: int, base_seed: int
    ) -> DraftBatch:
        """Return the fixed drafts."""
        self.calls.append((request, count, base_seed))
        return DraftBatch(
            drafts=tuple(
                TaggedDraft(
                    index=i,
                    seed=base_seed + i,
                    draft=Draft(format_version=1, lines=lines),
                )
                for i, lines in enumerate(self.drafts)
            ),
            requested=count,
            unusable=self.unusable,
        )

    def repair_line(self, request: SectionRequest, seed: int) -> str | None:
        """Return the line's next scripted attempt; None once the script ends."""
        assert request.repair is not None
        line_id = request.repair.line_id
        done = sum(
            r.repair is not None and r.repair.line_id == line_id
            for r, _ in self.repair_calls
        )
        self.repair_calls.append((request, seed))
        script = self.repairs.get(line_id, ())
        return script[done] if done < len(script) else None

    def notes(self) -> dict[str, RepairNote]:
        """The repair note of each repaired line."""
        return {r.repair.line_id: r.repair for r, _ in self.repair_calls if r.repair}


# --- fixtures ---------------------------------------------------------------


def _slot(
    bends: tuple[BendKind, ...] = (),
    strength: Strength = "normal",
    phrase_start: bool = False,
) -> Slot:
    return Slot(
        english_syllable="la",
        notes=(Note(pitch=60, onset=0.0, length=0.5),),
        strength=strength,
        phrase_start=phrase_start,
        bends=bends,
    )


def _line(
    line_id: str,
    slots: int = 3,
    *,
    group: str | None = None,
    lock: Lock = "none",
    locked: str | None = None,
    bends: dict[int, tuple[BendKind, ...]] | None = None,
    kept: tuple[KeptText, ...] = (),
) -> Line:
    bends = bends or {}
    return Line(
        id=line_id,
        english=f"english {line_id}",
        rhyme_group=group,
        slots=tuple(_slot(bends.get(i, ())) for i in range(slots)),
        kept_text=kept,
        lock=lock,
        locked_hebrew=locked,
    )


def _song(*sections: Section) -> Song:
    return Song(
        format_version=1,
        title="Invented song",
        voice=Voice(singer="male", addressee="female"),
        register="poetic",
        sections=sections,
    )


def request_song() -> Song:
    kept = KeptText(english="hello", hebrew="שלום", first_slot=0, slot_count=2)
    return _song(
        Section(id="intro", name="Intro", lines=(_line("i1"),)),
        Section(
            id="verse",
            name="Verse 1",
            voice=Voice(singer="female", addressee="plural"),
            lines=(
                _line(
                    "v1", 8, bends={0: ("pickup_drop",), 3: ("split",)}, kept=(kept,)
                ),
                _line("v2", group="A"),
                _line("v3", group="A", lock="hand_written", locked="אבג"),
            ),
        ),
        Section(id="outro", name="Outro", lines=(_line("o1"), _line("o2"))),
    )


FOUR = Section(id="s", name="S", lines=tuple(_line(f"l{i}") for i in range(4)))


# --- build_request ----------------------------------------------------------


def test_request_line_targets_follow_the_bends() -> None:
    request = build_request(request_song(), "verse", PRESET)
    v1 = request.lines[0]
    assert (v1.syllables, v1.syllables_min, v1.syllables_max) == (8, 7, 9)
    assert v1.kept_text == ("שלום",)
    assert v1.locked_hebrew is None
    assert [t.line_id for t in request.lines] == ["v1", "v2", "v3"]
    assert request.lines[1].rhyme_group == "A"


def test_request_locked_line_carries_its_hebrew() -> None:
    request = build_request(request_song(), "verse", PRESET)
    assert request.lines[2].locked_hebrew == "אבג"


def test_request_voice_override_register_context_preset() -> None:
    request = build_request(request_song(), "verse", PRESET)
    assert request.voice == Voice(singer="female", addressee="plural")
    assert request.register == "poetic"
    assert request.context == ("english i1", "english o1", "english o2")
    assert request.preset == PRESET.name
    assert request.repair is None
    assert (request.song_title, request.section_id, request.section_name) == (
        "Invented song",
        "verse",
        "Verse 1",
    )


def test_request_song_voice_and_no_context_at_the_edges() -> None:
    song = _song(FOUR)
    request = build_request(song, "s", PRESET)
    assert request.voice == song.voice
    assert request.context == ()


def test_unknown_section_raises_section_invalid() -> None:
    with pytest.raises(SectionInvalid) as caught:
        build_request(request_song(), "nope", PRESET)
    assert caught.value.code == "SECTION_INVALID"
    assert caught.value.exit_code == EXIT_INVALID_INPUT


def test_check_sections_lists_unknown_and_repeated_ids() -> None:
    with pytest.raises(SectionInvalid) as caught:
        check_sections(request_song(), ["verse", "nope", "verse"])
    assert caught.value.message == "2 section problem(s)"
    assert len(caught.value.problems) == 2
    assert caught.value.problems[0].startswith("nope: ")
    assert caught.value.problems[1].startswith("verse: ")


def test_check_sections_accepts_known_distinct_ids() -> None:
    check_sections(request_song(), ["verse", "intro"])


# --- run_section ------------------------------------------------------------

# A 3-slot line passes with a 3-letter word and fails with 2 letters.
PASS = {"l0": "אבג", "l1": "דהו"}


def _pass_share_drafts() -> list[dict[str, str]]:
    drafts = [{f"l{i}": "זח" for i in range(4)} for _ in range(10)]
    drafts[0]["l0"] = PASS["l0"]
    drafts[1]["l0"] = PASS["l0"]  # duplicate passing text
    drafts[2]["l1"] = PASS["l1"]
    drafts[3]["l2"] = "כל"  # a second failing text
    return drafts


def _run(
    song: Song,
    section_id: str,
    translator: TestTranslator,
    soft: StubSoft | None = None,
    effort: Effort | None = None,
) -> SectionLog:
    return run_section(
        song,
        section_id,
        translator,
        soft or StubSoft(),
        StubPhonology(),
        PRESET,
        effort or Effort(drafts=10),
    )


def test_pass_share_counts_every_draft_line() -> None:
    translator = TestTranslator(
        _pass_share_drafts(), unusable={"latin_letters": 2, "cut_off": 1}
    )
    log = _run(_song(FOUR), "s", translator)
    assert log.candidate_lines == 40
    assert log.passing_lines == 3
    assert log.pass_share == 0.075
    assert log.unique_candidate_lines == 7  # 4 x "זח", "כל", two passing texts
    assert log.unique_passing_lines == 2
    assert log.drafts.requested == 10
    assert log.drafts.usable == 10
    assert dict(log.drafts.unusable) == {"latin_letters": 2, "cut_off": 1}


def test_line_outcomes_count_and_pick() -> None:
    log = _run(_song(FOUR), "s", TestTranslator(_pass_share_drafts()))
    by_id = {o.line_id: o for o in log.lines}
    assert [o.line_id for o in log.lines] == ["l0", "l1", "l2", "l3"]
    assert (by_id["l0"].candidates, by_id["l0"].passing) == (10, 2)
    l0 = by_id["l0"].picked
    assert l0 is not None
    assert (l0.hebrew, l0.draft_index, l0.source) == (PASS["l0"], 0, "draft")
    assert by_id["l0"].repaired == "not_needed"
    assert not by_id["l0"].flagged
    assert by_id["l3"].passing == 0
    assert by_id["l3"].flagged
    assert (by_id["l3"].repaired, by_id["l3"].repair_attempts) == ("not_rescued", 10)
    assert (log.repair_tried, log.repair_rescued) == (2, 0)  # l2 and l3


def test_drafts_asked_with_effort_and_section_base_seed() -> None:
    song = _song(Section(id="a", name="A", lines=(_line("a1"),)), FOUR)
    translator = TestTranslator([{f"l{i}": "אבג" for i in range(4)}])
    _run(song, "s", translator, effort=Effort(drafts=7, seed=5))
    ((request, count, base_seed),) = translator.calls
    assert request.section_id == "s"
    assert count == 7
    assert base_seed == draft_seed(5, 1, 0)


def test_progress_is_called_with_each_phase_in_order() -> None:
    phases: list[str] = []
    log = run_section(
        _song(FOUR),
        "s",
        TestTranslator(_pass_share_drafts()),
        StubSoft(),
        StubPhonology(),
        PRESET,
        Effort(drafts=10),
        progress=phases.append,
    )
    assert phases == ["drafts", "scoring", "repair", "picking", "final"]
    assert list(log.seconds) == phases


def test_no_candidates_gives_zero_pass_share() -> None:
    translator = TestTranslator([], unusable={"wrong_line_count": 10})
    log = _run(_song(FOUR), "s", translator)
    assert (log.candidate_lines, log.passing_lines, log.pass_share) == (0, 0, 0.0)
    assert all(o.picked is None and o.flagged for o in log.lines)
    assert all(o.flag_reasons == ("no_candidate",) for o in log.lines)


def test_final_story_is_checked_once_more_on_the_picked_section() -> None:
    soft = StubSoft()
    drafts = [{f"l{i}": "זח" for i in range(4)} for _ in range(5)]
    drafts[2]["l1"] = PASS["l1"]
    log = _run(_song(FOUR), "s", TestTranslator(drafts), soft)
    assert len(soft.story_calls) == 6
    picked = tuple(o.picked.hebrew for o in log.lines if o.picked is not None)
    assert picked == ("זח", PASS["l1"], "זח", "זח")
    assert soft.story_calls[-1][1] == list(picked)
    assert log.story == _checked(picked)


def test_locked_line_is_added_and_anchors_its_section_story() -> None:
    section = Section(
        id="s",
        name="S",
        lines=(
            _line("a", group="A"),
            _line("b", group="A", lock="candidate", locked="דהו"),
        ),
    )
    soft = StubSoft()
    log = _run(_song(section), "s", TestTranslator([{"a": "אבג"}]), soft)
    locked = log.lines[1]
    assert (locked.line_id, locked.locked, locked.picked) == ("b", True, None)
    assert (locked.candidates, locked.repaired, locked.flagged) == (
        0,
        "not_needed",
        False,
    )
    assert soft.story_calls[-1] == (["english a", "english b"], ["אבג", "דהו"])


def test_locked_only_section_asks_no_drafts_and_checks_story() -> None:
    section = Section(
        id="s",
        name="S",
        lines=(
            _line("a", lock="hand_written", locked="אבג"),
            _line("b", lock="candidate", locked="דהו"),
        ),
    )
    soft = StubSoft()
    translator = TestTranslator([])
    log = _run(_song(section), "s", translator, soft)
    assert translator.calls == []
    assert (log.candidate_lines, log.pass_share) == (0, 0.0)
    assert log.drafts.requested == 0
    assert all(o.locked and o.candidates == 0 for o in log.lines)
    assert soft.story_calls == [(["english a", "english b"], ["אבג", "דהו"])]
    assert log.story == _checked(("אבג", "דהו"))


def test_seconds_cover_every_phase() -> None:
    log = _run(_song(FOUR), "s", TestTranslator(_pass_share_drafts()))
    assert list(log.seconds) == ["drafts", "scoring", "repair", "picking", "final"]
    assert all(v >= 0 for v in log.seconds.values())


# --- repair round -----------------------------------------------------------

# Every draft below misses a 3-slot line by one or two syllables.
SHORT = "de"
SHORTER = "f"
LONG = "ghij"
FIT = "xyz"

ONE = Section(id="s", name="S", lines=(_line("a"),))


def test_repair_stops_at_the_fourth_passing_attempt() -> None:
    translator = TestTranslator(
        [{"a": SHORT}], repairs={"a": (SHORTER, None, LONG, FIT, "uvw")}
    )
    log = _run(_song(ONE), "s", translator)
    (outcome,) = log.lines
    assert len(translator.repair_calls) == 4
    assert (outcome.repaired, outcome.repair_attempts) == ("rescued", 4)
    assert (log.repair_tried, log.repair_rescued) == (1, 1)
    picked = outcome.picked
    assert picked is not None
    assert (picked.hebrew, picked.source, picked.attempt, picked.draft_index) == (
        FIT,
        "repair",
        4,
        None,
    )
    assert not outcome.flagged
    assert outcome.flag_reasons == ()


def test_repair_that_never_passes_makes_ten_attempts() -> None:
    translator = TestTranslator([{"a": SHORT}], repairs={"a": (SHORTER,) * 20})
    log = _run(_song(ONE), "s", translator)
    (outcome,) = log.lines
    assert len(translator.repair_calls) == 10
    assert (outcome.repaired, outcome.repair_attempts) == ("not_rescued", 10)
    assert (log.repair_tried, log.repair_rescued) == (1, 0)


def test_a_line_with_a_passing_draft_is_not_repaired() -> None:
    translator = TestTranslator([{"a": SHORT}, {"a": FIT}])
    log = _run(_song(ONE), "s", translator)
    assert translator.repair_calls == []
    assert (log.repair_tried, log.repair_rescued) == (0, 0)
    assert log.lines[0].repaired == "not_needed"


def test_repairs_change_the_rescue_count_but_not_pass_share() -> None:
    drafts = [{"a": SHORT}, {"a": LONG}]
    never = _run(_song(ONE), "s", TestTranslator(drafts))
    rescued = _run(_song(ONE), "s", TestTranslator(drafts, repairs={"a": (FIT,)}))
    assert (never.repair_rescued, rescued.repair_rescued) == (0, 1)
    for log in (never, rescued):
        assert (log.candidate_lines, log.passing_lines, log.pass_share) == (2, 0, 0.0)
        assert log.unique_candidate_lines == 2
        assert (log.lines[0].candidates, log.lines[0].passing) == (2, 0)


def test_repair_seeds_use_section_line_position_and_attempt() -> None:
    lines = (_line("x", lock="hand_written", locked=FIT), _line("a"))
    song = _song(FOUR, Section(id="t", name="T", lines=lines))
    translator = TestTranslator([{"a": SHORT}])
    _run(song, "t", translator, effort=Effort(drafts=1, seed=5))
    assert [seed for _, seed in translator.repair_calls] == [
        repair_seed(5, 1, 1, j) for j in range(1, 11)
    ]


def test_repair_note_holds_the_three_best_distinct_candidates() -> None:
    drafts = [{"a": t} for t in (SHORTER, SHORT, SHORT, "klmnop", LONG)]
    translator = TestTranslator(drafts)
    _run(_song(ONE), "s", translator)
    request = translator.repair_calls[0][0]
    assert request.section_id == "s"
    note = translator.notes()["a"]
    assert [f.hebrew for f in note.failing] == [SHORT, LONG, SHORTER]
    assert [f.reasons for f in note.failing] == [
        ("1 syllable too few.",),
        ("1 syllable too many.",),
        ("2 syllables too few.",),
    ]


def test_reasons_name_crossing_words() -> None:
    line = Line(
        id="a",
        english="english a",
        rhyme_group=None,
        slots=(_slot(), _slot(phrase_start=True), _slot()),
    )
    translator = TestTranslator([{"a": "de f"}])
    _run(_song(Section(id="s", name="S", lines=(line,))), "s", translator)
    (failing,) = translator.notes()["a"].failing
    assert failing.reasons == ("words crossing a phrase boundary: de.",)


KEPT = "\u05e7\u05e7"


def test_reasons_name_strong_clashes_and_missing_kept_text() -> None:
    kept = KeptText(english="hello", hebrew=KEPT, first_slot=0, slot_count=2)
    line = Line(
        id="a",
        english="english a",
        rhyme_group=None,
        slots=(_slot(strength="weak"), _slot(strength="strong")),
        kept_text=(kept,),
    )
    translator = TestTranslator([{"a": "de"}])
    log = _run(_song(Section(id="s", name="S", lines=(line,))), "s", translator)
    reasons = translator.notes()["a"].failing[0].reasons
    assert reasons[0] == "words with a strong stress clash: de."
    assert KEPT in reasons[1]
    assert log.lines[0].flag_reasons == reasons


def test_repair_line_takes_the_story_share_of_the_best_draft() -> None:
    section = Section(id="s", name="S", lines=(_line("a"), _line("b")))
    translator = TestTranslator([{"a": SHORT, "b": "rst"}], repairs={"a": (FIT,)})
    soft = StubSoft()
    log = _run(_song(section), "s", translator, soft)
    picked = log.lines[0].picked
    assert picked is not None
    # The stub penalty of 1.0 is shared by the draft's two lines.
    assert picked.score.soft["story"] == 0.5
    assert picked.score.soft["naturalness"] == 0.0
    assert picked.score.soft_penalty == 0.5
    assert picked.score.rank_key == (0, 0, 0, 0.5)
    # One story check for the draft, one for the picked section, none per repair.
    assert len(soft.story_calls) == 2


def test_all_unusable_drafts_repair_with_an_empty_note() -> None:
    translator = TestTranslator([], unusable={"empty_line": 10}, repairs={"a": (FIT,)})
    log = _run(_song(ONE), "s", translator)
    assert translator.notes()["a"].failing == ()
    picked = log.lines[0].picked
    assert picked is not None
    assert picked.score.soft["story"] == 0.0
    assert log.lines[0].repaired == "rescued"


# --- flagged delivery -------------------------------------------------------


def test_least_bad_candidate_is_delivered_flagged_with_reasons() -> None:
    translator = TestTranslator([{"a": SHORTER}], repairs={"a": (SHORT,)})
    log = _run(_song(ONE), "s", translator)
    (outcome,) = log.lines
    assert outcome.picked is not None
    assert (outcome.picked.hebrew, outcome.picked.source) == (SHORT, "repair")
    assert outcome.flagged
    assert outcome.flag_reasons == ("1 syllable too few.",)


def test_only_unusable_drafts_and_repairs_give_no_candidate() -> None:
    translator = TestTranslator([], unusable={"cut_off": 10})
    log = _run(_song(ONE), "s", translator)
    (outcome,) = log.lines
    assert outcome.picked is None
    assert outcome.flagged
    assert outcome.flag_reasons == ("no_candidate",)
    assert (outcome.repaired, outcome.repair_attempts) == ("not_rescued", 10)


# --- run log ----------------------------------------------------------------


def test_run_pass_share_sums_over_sections_and_run_log_builds() -> None:
    log = _run(_song(FOUR), "s", TestTranslator(_pass_share_drafts()))
    empty = _run(_song(FOUR), "s", TestTranslator([]))
    assert run_pass_share([log, empty]) == 0.075
    assert run_pass_share([]) == 0.0
    run = RunLog(
        run_id="20261212T101500Z",
        vocalign_version="0.1.0",
        song_sha256="0" * 64,
        translator="test",
        model={"name": "stub"},
        preset=PRESET,
        effort=Effort(drafts=10),
        sections=(log,),
        pass_share=run_pass_share([log]),
        seconds=1.5,
    )
    assert run.format_version == 1
    assert run.sections[0].section_id == "s"


# --- import rule ------------------------------------------------------------


def test_scorer_softscore_and_picker_never_import_a_translator() -> None:
    root = Path(vocalign.__file__).parent
    imported: set[str] = set()
    for package in ("scorer", "softscore", "picker"):
        for path in (root / package).glob("**/*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Import):
                    imported.update(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imported.add(node.module)
    assert not {m for m in imported if m.startswith("vocalign.translator")}
