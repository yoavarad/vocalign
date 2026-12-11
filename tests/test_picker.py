"""Ranking and rhyme-aware picking (ydk:test:picker/picking.unit).

Candidates are hand-made; a stub phonology gives a fixed RhymeSound per text.
grade_rhyme is the real one.
"""

from collections.abc import Sequence
from typing import Literal

from vocalign.phonology import LineSounds, RhymeSound, WordSounds
from vocalign.picker import Candidate, pick, rank
from vocalign.scorer import LineScore
from vocalign.song import Line, Note, PronunciationOverride, Section, Slot, Song, Voice

Status = Literal["pass", "fail", "unreadable", "accepted_locked"]
RICH = RhymeSound(tail="om", onset="l", previous_vowel="a", open=False)
RICH_B = RhymeSound(tail="om", onset="l", previous_vowel="a", open=False)
PLAIN = RhymeSound(tail="om", onset="k", previous_vowel="o", open=False)
OTHER = RhymeSound(tail="am", onset="k", previous_vowel="i", open=False)
THIRD = RhymeSound(tail="en", onset="s", previous_vowel="e", open=False)
ANCHOR = RhymeSound(tail="om", onset="l", previous_vowel="a", open=False)


class StubPhonology:
    """Fixed rhyme sound per text."""

    def __init__(self, endings: dict[str, RhymeSound]) -> None:
        """Store the sound of each text."""
        self.endings = endings

    def analyze_line(
        self,
        text: str,
        overrides: Sequence[PronunciationOverride] = (),
        line_id: str | None = None,
    ) -> LineSounds:
        """Return one word with the fixed sound."""
        word = WordSounds(
            written=text,
            normalized=text,
            readable=True,
            forms=[],
            source="tool",
            rhyme_sound=self.endings[text],
        )
        return LineSounds(text=text, tool="renikud", tool_output="", words=[word])


def score(
    line_id: str, hebrew: str, key: tuple[int, int, int, float], status: Status = "pass"
) -> LineScore:
    return LineScore(
        line_id=line_id,
        section_id="s1",
        hebrew=hebrew,
        source="draft",
        status=status,
        syllable_count="pass",
        count_delta=0,
        phrase_boundary="pass",
        crossing_words=(),
        stress="pass",
        clashes=(),
        alignment=(),
        bends=(),
        forms_used=(),
        soft={},
        soft_penalty=0.0,
        rank_key=key,
    )


def cand(
    line_id: str,
    hebrew: str,
    key: tuple[int, int, int, float] = (0, 0, 0, 0.0),
    *,
    draft: int | None = 0,
    attempt: int | None = None,
    status: Status = "pass",
) -> Candidate:
    return Candidate(
        line_id=line_id,
        hebrew=hebrew,
        source="draft" if attempt is None else "repair",
        draft_index=draft,
        attempt=attempt,
        score=score(line_id, hebrew, key, status),
    )


def text(chosen: dict[str, Candidate | None], line_id: str) -> str:
    candidate = chosen[line_id]
    assert candidate is not None
    return candidate.hebrew


def make_line(line_id: str, group: str | None, locked: str | None = None) -> Line:
    slot = Slot(
        english_syllable="la",
        notes=(Note(pitch=60, onset=0.0, length=0.5),),
        strength="normal",
        bends=(),
        phrase_start=False,
    )
    return Line(
        id=line_id,
        english="la",
        rhyme_group=group,
        slots=(slot,),
        lock="none" if locked is None else "hand_written",
        locked_hebrew=locked,
    )


def make_song(*lines: Line) -> Song:
    return Song(
        format_version=1,
        title="Invented",
        voice=Voice(singer="male", addressee="female"),
        sections=(Section(id="s1", name="s1", lines=lines),),
    )


def test_rank_dedupe() -> None:
    cands = [
        cand("l1", "a", (2, 0, 0, 0.0), draft=0),
        cand("l1", "b", (1, 0, 0, 0.0), draft=1),
        cand("l1", "a", (0, 0, 0, 0.0), draft=2),
        cand("l1", "c", (3, 0, 0, 0.0), draft=3),
        cand("l1", "d", (4, 0, 0, 0.0), draft=4),
        cand("l1", "e", (5, 0, 0, 0.0), draft=5),
        cand("l1", "f", (6, 0, 0, 0.0), draft=6),
    ]
    kept = rank(cands)
    assert [c.hebrew for c in kept] == ["a", "b", "c", "d", "e"]
    assert kept[0].draft_index == 2


def test_rank_ties_by_draft_then_attempt() -> None:
    cands = [
        cand("l1", "r2", draft=None, attempt=2),
        cand("l1", "r1", draft=None, attempt=1),
        cand("l1", "d1", draft=1),
        cand("l1", "d0", draft=0),
    ]
    assert [c.hebrew for c in rank(cands, keep=4)] == ["d0", "d1", "r1", "r2"]


def test_passing_only() -> None:
    phon = StubPhonology({"p1": RICH, "p2": RICH, "f1": RICH})
    ranked = {
        "l1": [
            cand("l1", "f1", (0, 0, 0, 0.0), status="fail"),
            cand("l1", "p1", (1, 0, 0, 0.0)),
            cand("l1", "p2", (2, 0, 0, 0.0)),
        ]
    }
    song = make_song(make_line("l1", None))
    assert pick(song, "s1", ranked, phon)["l1"] == ranked["l1"][1]


def test_least_bad() -> None:
    phon = StubPhonology({"f1": RICH, "f2": RICH})
    ranked = {
        "l1": [
            cand("l1", "f1", (1, 0, 0, 0.0), status="fail"),
            cand("l1", "f2", (2, 0, 0, 0.0), status="fail"),
        ]
    }
    song = make_song(make_line("l1", None))
    assert pick(song, "s1", ranked, phon)["l1"] == ranked["l1"][0]


def test_no_candidates_gives_none() -> None:
    song = make_song(make_line("l1", None))
    assert pick(song, "s1", {"l1": []}, StubPhonology({})) == {"l1": None}


def test_rhyme_first() -> None:
    phon = StubPhonology({"a1": OTHER, "a2": RICH, "b1": THIRD, "b2": RICH_B})
    ranked = {
        "l1": [cand("l1", "a1", (0, 0, 0, 0.0)), cand("l1", "a2", (1, 0, 0, 0.0))],
        "l2": [cand("l2", "b1", (0, 0, 0, 0.0)), cand("l2", "b2", (1, 0, 0, 0.0))],
    }
    song = make_song(make_line("l1", "A"), make_line("l2", "A"))
    chosen = pick(song, "s1", ranked, phon)
    assert text(chosen, "l1") == "a2"
    assert text(chosen, "l2") == "b2"


def test_equal_grades_use_summed_rank_keys() -> None:
    phon = StubPhonology({"a1": RICH, "a2": RICH, "b1": RICH, "b2": RICH})
    ranked = {
        "l1": [cand("l1", "a1", (5, 0, 0, 0.0)), cand("l1", "a2", (0, 0, 0, 0.0))],
        "l2": [cand("l2", "b1", (5, 0, 0, 0.0)), cand("l2", "b2", (1, 0, 0, 0.0))],
    }
    song = make_song(make_line("l1", "A"), make_line("l2", "A"))
    chosen = pick(song, "s1", ranked, phon)
    assert (text(chosen, "l1"), text(chosen, "l2")) == ("a2", "b2")


def test_locked_anchor() -> None:
    phon = StubPhonology({"lock": ANCHOR, "x1": OTHER, "x2": RICH})
    ranked = {
        "l2": [cand("l2", "x1", (0, 0, 0, 0.0)), cand("l2", "x2", (3, 0, 0, 0.0))]
    }
    song = make_song(make_line("l1", "A", locked="lock"), make_line("l2", "A"))
    chosen = pick(song, "s1", ranked, phon)
    assert "l1" not in chosen
    assert text(chosen, "l2") == "x2"


def test_ungrouped_lines_take_first_option() -> None:
    phon = StubPhonology({"a": RICH, "b": OTHER})
    ranked = {"l1": [cand("l1", "a"), cand("l1", "b", (1, 0, 0, 0.0))]}
    song = make_song(make_line("l1", None))
    assert text(pick(song, "s1", ranked, phon), "l1") == "a"


def test_empty_line_leaves_group() -> None:
    phon = StubPhonology({"a1": OTHER, "a2": RICH, "c1": RICH})
    ranked = {
        "l1": [cand("l1", "a1"), cand("l1", "a2", (1, 0, 0, 0.0))],
        "l2": [],
        "l3": [cand("l3", "c1")],
    }
    song = make_song(make_line("l1", "A"), make_line("l2", "A"), make_line("l3", "A"))
    chosen = pick(song, "s1", ranked, phon)
    assert chosen["l2"] is None
    assert text(chosen, "l1") == "a2"


def test_deterministic_625() -> None:
    endings = {
        f"w{i}{j}": (RICH if (i + j) % 2 else OTHER) for i in range(4) for j in range(5)
    }
    phon = StubPhonology(endings)
    ranked = {
        f"l{i}": [cand(f"l{i}", f"w{i}{j}", (j, 0, 0, 0.0)) for j in range(5)]
        for i in range(4)
    }
    song = make_song(*(make_line(f"l{i}", "A") for i in range(4)))
    first = pick(song, "s1", ranked, phon)
    assert first == pick(song, "s1", ranked, phon)
    assert all(c is not None for c in first.values())


def test_rich_beats_plain_despite_worse_key() -> None:
    phon = StubPhonology({"a": RICH, "b1": PLAIN, "b2": RICH_B})
    ranked = {
        "l1": [cand("l1", "a", (0, 0, 0, 0.0))],
        "l2": [cand("l2", "b1", (0, 0, 0, 0.0)), cand("l2", "b2", (9, 0, 0, 0.0))],
    }
    song = make_song(make_line("l1", "A"), make_line("l2", "A"))
    assert text(pick(song, "s1", ranked, phon), "l2") == "b2"


def test_equal_grade_and_keys_pick_earliest() -> None:
    phon = StubPhonology({"a": RICH, "b1": RICH, "b2": RICH})
    ranked = {
        "l1": [cand("l1", "a")],
        "l2": [cand("l2", "b1", draft=0), cand("l2", "b2", draft=1)],
    }
    song = make_song(make_line("l1", "A"), make_line("l2", "A"))
    assert text(pick(song, "s1", ranked, phon), "l2") == "b1"
