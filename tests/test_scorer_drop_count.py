"""A word costs the same whichever form the sound tool returned (ADR 0010).

ydk:req:scorer/syllable-count rules 1 and 4 read optional_dropped, which is
counted from the word's fullest form. Words come from Phonology on a stub tool.
"""

import pytest

from vocalign.phonology import Phonology, ToolName, WordSounds
from vocalign.scorer import check_line, enumerate_form_combinations, load_preset
from vocalign.song import Line, Note, Slot

STRESS = chr(0x02C8)
FULL, CONTRACTED = "ze'man", "zm'an"


class Fixed:
    """Stub SoundTool answering one fixed output."""

    def __init__(self, output: str) -> None:
        self.output = output.replace("'", STRESS)

    def name(self) -> ToolName:
        """Tool id."""
        return "renikud"

    def phonemize_line(self, text: str) -> str:
        """Answer the fixed output."""
        return self.output


def zman(answer: str) -> WordSounds:
    return Phonology(Fixed(answer)).analyze_line("זמן").words[0]


def slots(count: int) -> Line:
    slot = Slot(
        english_syllable="la",
        notes=(Note(pitch=60, onset=0.0, length=0.5),),
        strength="normal",
        phrase_start=False,
        bends=(),
    )
    return Line(id="l1", english="la", slots=(slot,) * count)


def tried(word: WordSounds) -> list[tuple[list[str], int]]:
    combos = enumerate_form_combinations([word], limit=256).combinations
    return [
        (
            [s.phonemes for s in word.forms[c[0]].syllables],
            word.forms[c[0]].optional_dropped,
        )
        for c in combos
    ]


def test_search_order_is_the_same_for_both_answers() -> None:
    assert tried(zman(FULL)) == tried(zman(CONTRACTED))
    assert tried(zman(FULL)) == [(["ze", "man"], 0), (["zman"], 1)]


@pytest.mark.parametrize(("count", "dropped"), [(2, 0), (1, 1)])
def test_chosen_form_costs_the_same_for_both_answers(count: int, dropped: int) -> None:
    chosen = []
    for answer in (FULL, CONTRACTED):
        word = zman(answer)
        combos = enumerate_form_combinations([word], limit=256).combinations
        rules = check_line(slots(count), [word], combos, load_preset())
        form = word.forms[rules.forms_used[0]]
        chosen.append(([s.phonemes for s in form.syllables], rules.optional_dropped))
        assert rules.syllable_count == "pass"
    assert chosen[0] == chosen[1]
    assert chosen[0][1] == dropped
