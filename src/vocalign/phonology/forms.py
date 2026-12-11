"""Rules on a word's forms: overrides, optional syllables, prefixes, rhyme sound.

Implements hebrew-phonology.md#analysing-a-line steps 3, 5, 6 and 7.
"""

import re
from typing import Literal

from vocalign.phonology.entities import RhymeSound, Suffix, Syllable, WordForm
from vocalign.phonology.syllables import AFFRICATES, STRESS, VOWELS
from vocalign.song import PronunciationOverride

PREFIX_LETTERS = frozenset("והבכלמש")
FURTIVE_LETTERS = frozenset("חע")
GLOTTAL_STOP = chr(0x0294)
CHI = chr(0x03C7)
FURTIVE_SYLLABLES = ("a" + CHI, "a" + GLOTTAL_STOP)
NO_SHVA_CONSONANTS = (GLOTTAL_STOP, "h")
YOD = "\u05d9"
VAV = "\u05d5"
# A geresh after a Hebrew letter, or an apostrophe typed for one between two
# Hebrew letters; a closing quote after a word is not a geresh (V1 guard).
GERESH = re.compile("[\u05d0-\u05ea](?:\u05f3|['\u2019](?=[\u05d0-\u05ea]))")
FormRule = Literal[
    "spoken",
    "furtive_patah",
    "shva_drop",
    "shva_restore",
    "furtive_patah_shva_drop",
    "furtive_patah_shva_restore",
]
# (spelling, sound, suffix) per ydk:req:scorer/rhyme-grade.
SUFFIXES: tuple[tuple[str, str, Suffix], ...] = (
    ("ים", "im", "im"),
    ("ות", "ot", "ot"),
    ("ות", "ut", "ut"),
    ("תי", "ti", "ti"),
    ("נו", "nu", "nu"),
    ("תם", "tem", "tem"),
    ("תן", "ten", "ten"),
    ("ית", "it", "it"),
)


def _onset(phonemes: str) -> str:
    """Consonants before the first vowel."""
    end = next((i for i, c in enumerate(phonemes) if c in VOWELS), len(phonemes))
    return phonemes[:end]


def _one_consonant(sounds: str) -> bool:
    return (len(sounds) == 1 and sounds not in VOWELS) or sounds in AFFRICATES


def _furtive_patah(form: WordForm) -> WordForm | None:
    """Rule 1: merge a final onsetless a + chi or glottal stop into the one before."""
    if len(form.syllables) < 2 or form.syllables[-1].phonemes not in FURTIVE_SYLLABLES:
        return None
    *rest, before, last = form.syllables
    merged = Syllable(
        phonemes=before.phonemes + last.phonemes,
        stressed=before.stressed or last.stressed,
        prefix=False,
    )
    return WordForm(syllables=[*rest, merged], optional_dropped=0)


def _two_consonants(onset: str) -> tuple[str, str] | None:
    """Split an onset into exactly two consonants (an affricate counts as one)."""
    first = next((a for a in AFFRICATES if onset.startswith(a)), onset[:1])
    second = onset[len(first) :]
    return (first, second) if _one_consonant(first) and _one_consonant(second) else None


def _vowel_letter_second(normalized: str) -> bool:
    """V2: the second letter is yod or a single vav (not part of a doubled vav)."""
    second = normalized[1:2]
    return second == YOD or (
        second == VAV and VAV not in (normalized[0], normalized[2:3])
    )


def _shva_allowed(pair: tuple[str, str] | None, normalized: str) -> bool:
    """V2 guards, shared by drop and restore."""
    return (
        pair is not None
        and pair[0] != pair[1]
        and pair[0] not in NO_SHVA_CONSONANTS
        and pair[1] not in NO_SHVA_CONSONANTS
        and not _vowel_letter_second(normalized)
    )


def _shva_drop(form: WordForm, normalized: str) -> WordForm | None:
    """V1 drop: an unstressed initial consonant + e before a single consonant."""
    if len(form.syllables) < 2:
        return None
    first, second, *rest = form.syllables
    consonant = first.phonemes.removesuffix("e")
    onset = _onset(second.phonemes)
    if (
        first.stressed
        or not first.phonemes.endswith("e")
        or _two_consonants(consonant + onset) != (consonant, onset)
        or not _shva_allowed((consonant, onset), normalized)
    ):
        return None
    joined = Syllable(
        phonemes=consonant + second.phonemes, stressed=second.stressed, prefix=False
    )
    return WordForm(syllables=[joined, *rest], optional_dropped=0)


def _shva_restore(form: WordForm, normalized: str, written: str) -> WordForm | None:
    """V1 restore: e between two initial consonants, in an unstressed syllable."""
    first, *rest = form.syllables
    pair = _two_consonants(_onset(first.phonemes))
    if pair is None or not _shva_allowed(pair, normalized) or GERESH.search(written):
        return None
    consonant = pair[0]
    restored = Syllable(phonemes=consonant + "e", stressed=False, prefix=False)
    remainder = Syllable(
        phonemes=first.phonemes[len(consonant) :],
        stressed=first.stressed,
        prefix=False,
    )
    return WordForm(syllables=[restored, remainder, *rest], optional_dropped=0)


def _from_fullest(forms: list[WordForm]) -> list[WordForm]:
    """Set optional_dropped: syllables fewer than the word's fullest form."""
    fullest = max(len(form.syllables) for form in forms)
    return [
        form.model_copy(update={"optional_dropped": fullest - len(form.syllables)})
        for form in forms
    ]


def labelled_forms(
    spoken: WordForm, normalized: str, written: str
) -> list[tuple[FormRule, WordForm]]:
    """optional_forms, each with the rule that made it."""
    furtive = _furtive_patah(spoken) if normalized[-1:] in FURTIVE_LETTERS else None
    drop = _shva_drop(spoken, normalized)
    if drop is not None:
        shva, rule, both_rule = drop, "shva_drop", "furtive_patah_shva_drop"
        both = _shva_drop(furtive, normalized) if furtive else None
    else:
        shva = _shva_restore(spoken, normalized, written)
        rule, both_rule = "shva_restore", "furtive_patah_shva_restore"
        both = _shva_restore(furtive, normalized, written) if furtive and shva else None
    candidates: list[tuple[FormRule, WordForm | None]] = [
        ("spoken", spoken),
        ("furtive_patah", furtive),
        (rule, shva),
        (both_rule, both),
    ]
    made = [(r, f, rank) for rank, (r, f) in enumerate(candidates) if f is not None]
    spoken_count = len(spoken.syllables)
    made.sort(key=lambda m: (abs(len(m[1].syllables) - spoken_count), m[2]))
    forms = _from_fullest([f for _, f, _ in made])
    return [(r, f) for (r, _, _), f in zip(made, forms, strict=True)]


def optional_forms(spoken: WordForm, normalized: str, written: str) -> list[WordForm]:
    """Spoken form, then rule forms (ydk:req:phonology/optional-syllables, ADR 0010).

    Order: spoken first, then by syllable-count difference from it, then V3
    before V1, then both. optional_dropped counts from the fullest form, so a
    word costs the same whichever form the tool returned.
    """
    return [form for _, form in labelled_forms(spoken, normalized, written)]


def override_forms(override: PronunciationOverride) -> list[WordForm]:
    """Parse override forms (dotted syllables, stress mark); first is spoken."""
    parsed = [
        [
            Syllable(
                phonemes=part.replace(STRESS, ""), stressed=STRESS in part, prefix=False
            )
            for part in form.split(".")
        ]
        for form in override.forms
    ]
    return _from_fullest([WordForm(syllables=s, optional_dropped=0) for s in parsed])


def mark_prefix(
    forms: list[WordForm], normalized: str, prefix_syllable: bool | None
) -> list[WordForm]:
    """Set the first syllable's prefix flag (ydk:req:phonology/prefix-syllable).

    forms[0] must be the spoken form. prefix_syllable, when not None, comes from
    an override and replaces the rule.
    Either way, no separate prefix syllable exists (so none is marked) in a
    one-syllable form or in a form whose first syllable differs from the fullest
    form's (the first form with the most syllables), i.e. the prefix vowel was
    dropped and merged into the next syllable. So a restored first syllable
    takes the spelling rule, and the marks do not depend on the spoken form.
    """
    fullest = max(forms, key=lambda form: len(form.syllables))
    full_first = fullest.syllables[0].phonemes
    marked = []
    for form in forms:
        first, *rest = form.syllables
        is_prefix = (
            len(form.syllables) >= 2
            and first.phonemes == full_first
            and (
                prefix_syllable
                if prefix_syllable is not None
                else normalized[:1] in PREFIX_LETTERS and not first.stressed
            )
        )
        marked.append(
            WordForm(
                syllables=[first.model_copy(update={"prefix": is_prefix}), *rest],
                optional_dropped=form.optional_dropped,
            )
        )
    return marked


def rhyme_sound(spoken: WordForm, normalized: str) -> RhymeSound:
    """Rhyme sound of the spoken form (ydk:entity:phonology/RhymeSound)."""
    syllables = spoken.syllables
    k = next(i for i, s in enumerate(syllables) if s.stressed)
    onset = _onset(syllables[k].phonemes)
    tail = syllables[k].phonemes[len(onset) :] + "".join(
        s.phonemes for s in syllables[k + 1 :]
    )
    previous = syllables[k - 1].phonemes if k else ""
    sound = "".join(s.phonemes for s in syllables)
    return RhymeSound(
        tail=tail,
        onset=onset,
        previous_vowel=next((c for c in previous if c in VOWELS), ""),
        open=len(tail) == 1 and tail in VOWELS,
        suffix=next(
            (
                suffix
                for spelling, sounds, suffix in SUFFIXES
                if normalized.endswith(spelling) and sound.endswith(sounds)
            ),
            None,
        ),
    )
