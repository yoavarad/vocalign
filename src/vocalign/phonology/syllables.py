"""Phoneme token to syllables (ydk:req:phonology/syllable-split)."""

from itertools import pairwise

from vocalign.phonology.entities import Syllable, UnreadableReason, WordForm
from vocalign.phonology.normalize import strip_punctuation

STRESS = chr(0x02C8)  # IPA primary stress mark
VOWELS = frozenset("aeiou")
AFFRICATES = ("ts", "tʃ", "dʒ")


def _units(token: str) -> tuple[list[str], int | None]:
    """Return sound units and the index of the first vowel after the stress mark."""
    units: list[str] = []
    stress_at: int | None = None
    stress_seen = False
    i = 0
    while i < len(token):
        if token[i] == STRESS:
            stress_seen = True
            i += 1
            continue
        unit = next((a for a in AFFRICATES if token.startswith(a, i)), token[i])
        if stress_seen and stress_at is None and unit in VOWELS:
            stress_at = len(units)
        units.append(unit)
        i += len(unit)
    return units, stress_at


def split_syllables(token: str) -> WordForm | UnreadableReason:
    """Split one tool token into the spoken form, or say why the word is unreadable."""
    units, stress_at = _units(strip_punctuation(token))
    vowels = [i for i, unit in enumerate(units) if unit in VOWELS]
    if not vowels:
        return "no_vowel"
    if stress_at is None:
        return "no_stress"

    # Start of each syllable: the first one at 0; later ones per the consonant rule.
    starts = [0]
    for prev, nxt in pairwise(vowels):
        consonants = nxt - prev - 1
        starts.append(nxt - consonants + (1 if consonants >= 2 else 0))
    ends = [*starts[1:], len(units)]

    return WordForm(
        syllables=[
            Syllable(
                phonemes="".join(units[start:end]),
                stressed=start <= stress_at < end,
                prefix=False,
            )
            for start, end in zip(starts, ends, strict=True)
        ],
        optional_dropped=0,
    )
